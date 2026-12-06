import os, sys
from collections import deque
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci, joblib
import pandas as pd
import xml.etree.ElementTree as ET

SEMAFOROS = ["348420366", "348425196", "348416319"]
VERDE_AVENIDA, VERDE_TRANSVERSAL = 0, 2
RIVAL = {VERDE_AVENIDA: VERDE_TRANSVERSAL, VERDE_TRANSVERSAL: VERDE_AVENIDA}

MIN_VERDE, MAX_VERDE = 10, 60        # segundos (regras de segurança, iguais para todas as políticas)
MIN_VERDE_TRAVESSIA = 14             # CONTRAN: 4 s de verde do pedestre + 12 m ÷ 1,2 m/s
MIN_VERDE_AVENIDA = 20               # preditivo: verde mínimo maior para o pelotão da avenida atravessar
EXTRA_CHUVA = 5                      # preditivo: +5 s de verde mínimo com chuva
HORIZONTE_S = 15                     # preditivo: olha quem chega nos próximos 15 s
PESO_ONIBUS = 10                     # preditivo: 1 ônibus = 10 carros
ESPERA_LIMITE = 35                   # preditivo: ninguém espera mais que isso no vermelho (justiça)
# trechos da avenida antes de cada semáforo, do mais distante ao mais próximo
AVENIDA_ANTES = {"348420366": ["863367578#0", "863367578#3", "863367578#3_conv"],
                 "348425196": ["863367578#4", "863367578#5"],
                 "348416319": ["863367578#6", "863367578#7", "863367578#8"]}

os.makedirs("resultados", exist_ok=True)


def ruas_por_fase(tls):
    """Descobre quais ruas ficam verdes em cada fase, lendo o programa do semáforo."""
    estado = {i: f.state for i, f in enumerate(traci.trafficlight.getAllProgramLogics(tls)[0].phases)}
    links = traci.trafficlight.getControlledLinks(tls)
    ruas = {VERDE_AVENIDA: set(), VERDE_TRANSVERSAL: set()}
    for idx, conexoes in enumerate(links):
        for entrada, _, _ in conexoes:
            rua = traci.lane.getEdgeID(entrada)
            for fase in ruas:
                if estado[fase][idx] in "Gg":
                    ruas[fase].add(rua)
                    if rua.endswith("_conv"):
                        ruas[fase].add(rua[:-len("_conv")])
    return {f: sorted(r) for f, r in ruas.items()}


def fila(ruas):
    """Veículos parados nas ruas."""
    return sum(traci.edge.getLastStepHaltingNumber(r) for r in ruas)


def chegando(ruas, distancia=80, so_onibus=False):
    """Veículos (parados ou andando) nos últimos `distancia` metros antes do semáforo."""
    total = 0
    for rua in ruas:
        if rua + "_conv" in ruas:
            continue
        for i in range(traci.edge.getLaneNumber(rua)):
            faixa = f"{rua}_{i}"
            comprimento = traci.lane.getLength(faixa)
            for v in traci.lane.getLastStepVehicleIDs(faixa):
                if so_onibus and traci.vehicle.getVehicleClass(v) != "bus":
                    continue
                if so_onibus and traci.vehicle.isAtBusStop(v):
                    continue                    # ônibus embarcando no ponto não está esperando o verde
                if comprimento - traci.vehicle.getLanePosition(v) <= distancia:
                    total += 1
    return total


def zona(tls, fase, ruas):
    """Trechos onde estão os veículos que vão usar este verde."""
    return AVENIDA_ANTES[tls] if fase == VERDE_AVENIDA else ruas[fase]


def chegam_em(trechos, segundos, so_onibus=False):
    """Veículos em movimento que chegam ao semáforo nos próximos `segundos` (pela distância e velocidade)."""
    total, distancia_depois = 0, 0.0
    for rua in reversed(trechos):                       # do semáforo para trás
        comprimento = traci.lane.getLength(rua + "_0")
        for v in traci.edge.getLastStepVehicleIDs(rua):
            if so_onibus and traci.vehicle.getVehicleClass(v) != "bus":
                continue
            velocidade = traci.vehicle.getSpeed(v)
            if velocidade < 1:                          # parado: já conta na fila
                continue
            distancia = comprimento - traci.vehicle.getLanePosition(v) + distancia_depois
            if distancia / velocidade <= segundos:
                total += 1
        distancia_depois += comprimento
    return total


def maior_espera(trechos):
    """Maior tempo (s) que um veículo está parado nestes trechos."""
    maior = 0.0
    for rua in trechos:
        for v in traci.edge.getLastStepVehicleIDs(rua):
            maior = max(maior, traci.vehicle.getWaitingTime(v))
    return maior


class Previsor:
    """Conta as chegadas por minuto e pergunta ao Random Forest quantas virão nos próximos 5 min."""
    def __init__(self, ruas):
        pacote = joblib.load("modelo_chegadas.joblib")
        self.modelo, self.X = pacote["modelo"], pacote["variaveis"]
        self.cod = {str(k): v for k, v in pacote["tls_codigos"].items()}   # IDs como texto
        self.janela = pacote["horizonte"] * 60                              # 5 min em segundos
        self.ruas = ruas
        chaves = [(tls, f) for tls in SEMAFOROS for f in RIVAL]
        self.presentes = {k: set() for k in chaves}
        self.contagem = {k: 0 for k in chaves}
        self.historico = {k: deque(maxlen=60) for k in chaves}
        self.taxa = {k: 0.0 for k in chaves}                                 # veículos por segundo previstos

    def passo(self, t):
        for (tls, f) in self.presentes:
            agora = set()
            for rua in self.ruas[tls][f]:
                agora.update(traci.edge.getLastStepVehicleIDs(rua))
            self.contagem[(tls, f)] += len(agora - self.presentes[(tls, f)])
            self.presentes[(tls, f)] = agora
        if t % 60 == 0:
            for k in self.contagem:
                self.historico[k].append(self.contagem[k])
                self.contagem[k] = 0
            self.prever(t)

    def prever(self, t):
        minuto = int(t // 60) % 1440
        linhas, chaves = [], []
        for (tls, f), h in self.historico.items():
            if len(h) < 5:                                          # aquecimento: ainda sem histórico
                continue
            h = list(h)
            u15 = h[-15:]
            linhas.append({"hora": minuto // 60, "minuto": minuto, "avenida": int(f == VERDE_AVENIDA),
                           "tls_id": self.cod[tls], "ult_5": sum(h[-5:]),
                           "ult_15": sum(u15) * 15 / len(u15), "ult_60": sum(h) * 60 / len(h)})
            chaves.append((tls, f))
        if linhas:
            previsto = self.modelo.predict(pd.DataFrame(linhas)[self.X])
            for k, p in zip(chaves, previsto):
                self.taxa[k] = max(p, 0) / self.janela


def terminar_verde(politica, fase, tempo_verde, ruas, chuva=False, taxa=None, tls=None):
    rival = RIVAL[fase]
    if politica.startswith("preditivo"):
        minimo = MIN_VERDE_AVENIDA if fase == VERDE_AVENIDA else MIN_VERDE_TRAVESSIA
        minimo += EXTRA_CHUVA if chuva else 0
    else:
        minimo = MIN_VERDE_TRAVESSIA if fase == VERDE_TRANSVERSAL else MIN_VERDE
    if tempo_verde < minimo:     return False      # segurança: verde mínimo (inclui travessia do pedestre)
    if tempo_verde >= MAX_VERDE: return True       # justiça: verde máximo

    if politica == "reativo":
        return chegando(ruas[fase]) == 0 and fila(ruas[rival]) > 0

    if politica.startswith("preditivo"):           # "preditivo" e "preditivo_sem_ia"
        aqui_z, outro_z = zona(tls, fase, ruas), zona(tls, rival, ruas)
        if maior_espera(outro_z) >= ESPERA_LIMITE:              # justiça: ninguém espera demais
            return True
        if fase == VERDE_TRANSVERSAL and chegam_em(outro_z, HORIZONTE_S, so_onibus=True) > 0:
            return True                                          # verde antecipado para o ônibus
        if fase == VERDE_TRANSVERSAL and chegando(ruas[fase]) > 0:
            return False                                         # deixa a fila da transversal escoar
        if chegam_em(aqui_z, HORIZONTE_S, so_onibus=True) > 0:   # verde estendido para o ônibus
            return False
        aqui = fila(aqui_z) + max(chegam_em(aqui_z, HORIZONTE_S), taxa[fase] * HORIZONTE_S)
        outro = (fila(outro_z) + max(chegam_em(outro_z, HORIZONTE_S), taxa[rival] * HORIZONTE_S)
                 + PESO_ONIBUS * chegando(ruas[rival], so_onibus=True))
        return outro > aqui

    raise ValueError(f"Política desconhecida: {politica}")


def rodar(politica, cenario, seed=1, gui=False):
    saida = f"resultados/{politica}_{cenario}_s{seed}.xml"
    cmd = ["sumo-gui" if gui else "sumo", "-c", f"cenario_{cenario}.sumocfg",
           "--seed", str(seed), "--tripinfo-output", saida,
           "--tripinfo-output.write-unfinished", "true", "--no-step-log", "true"]
    if gui:
        cmd += ["--start", "--quit-on-end", "--delay", "50"]
    traci.start(cmd)

    chuva = "chuva" in cenario
    ruas = {tls: ruas_por_fase(tls) for tls in SEMAFOROS}
    previsor = Previsor(ruas) if politica == "preditivo" else None    # só o preditivo usa o modelo
    ultima = {tls: -1 for tls in SEMAFOROS}
    inicio = {tls: 0 for tls in SEMAFOROS}
    try:
        while traci.simulation.getMinExpectedNumber() > 0:
            traci.simulationStep()
            if politica == "fixo":
                continue                               # SUMO roda o programa com onda verde
            t = traci.simulation.getTime()
            if previsor:
                previsor.passo(t)
            for tls in SEMAFOROS:
                fase = traci.trafficlight.getPhase(tls)
                if fase != ultima[tls]:
                    ultima[tls], inicio[tls] = fase, t
                if fase not in RIVAL:                  # amarelo: o SUMO conduz
                    continue
                traci.trafficlight.setPhaseDuration(tls, 1000)   # o fim do verde é decisão nossa
                if previsor:
                    taxa = {f: previsor.taxa[(tls, f)] for f in RIVAL}
                else:
                    taxa = {f: 0.0 for f in RIVAL}     # sem IA: previsão do modelo = 0
                if terminar_verde(politica, fase, t - inicio[tls], ruas[tls], chuva, taxa, tls):
                    traci.trafficlight.setPhase(tls, fase + 1)   # vai para o amarelo
    finally:
        traci.close()

    viagens = pd.DataFrame([v.attrib for v in ET.parse(saida).getroot().iter("tripinfo")])
    for c in ["waitingTime", "timeLoss", "duration", "departDelay"]:
        viagens[c] = viagens[c].astype(float)
    viagens["waitingTime"] += viagens["departDelay"]     # espera para entrar na rede também conta
    viagens["timeLoss"]    += viagens["departDelay"]
    res = {"politica": politica, "cenario": cenario, "seed": seed}
    for nome, grupo in [("carros", viagens[viagens.vType != "onibus"]),
                        ("onibus", viagens[viagens.vType == "onibus"])]:
        res[f"{nome}_n"] = len(grupo)
        res[f"{nome}_espera"] = round(float(grupo.waitingTime.mean()), 1)
        res[f"{nome}_atraso"] = round(float(grupo.timeLoss.mean()), 1)
    return res


if __name__ == "__main__":
    politica = sys.argv[1] if len(sys.argv) > 1 else "reativo"
    cenario  = sys.argv[2] if len(sys.argv) > 2 else "pico"
    print(rodar(politica, cenario, gui="gui" in sys.argv))
import os, sys
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import traci
import pandas as pd
from controlador_pituba import ruas_por_fase, SEMAFOROS, VERDE_AVENIDA, VERDE_TRANSVERSAL

GRUPOS = {VERDE_AVENIDA: "avenida", VERDE_TRANSVERSAL: "transversal"}
SEEDS = [1, 2, 3, 4]          # cada seed = um "dia" diferente

linhas = []
for dia, seed in enumerate(SEEDS, start=1):
    traci.start(["sumo", "-c", "cenario_dia.sumocfg", "--seed", str(seed), "--no-step-log", "true"])
    ruas = {tls: ruas_por_fase(tls) for tls in SEMAFOROS}
    presentes = {(tls, f): set() for tls in SEMAFOROS for f in GRUPOS}
    contagem = {k: 0 for k in presentes}

    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        t = traci.simulation.getTime()
        for (tls, f) in presentes:
            agora = set()
            for rua in ruas[tls][f]:
                agora.update(traci.edge.getLastStepVehicleIDs(rua))
            contagem[(tls, f)] += len(agora - presentes[(tls, f)])   # veículos que acabaram de chegar
            presentes[(tls, f)] = agora
        if t % 60 == 0:                                              # fecha o minuto
            minuto = int(t // 60) - 1
            for (tls, f), n in contagem.items():
                linhas.append({"dia": dia, "minuto": minuto, "hora": (minuto // 60) % 24,
                               "tls": tls, "grupo": GRUPOS[f], "chegadas": n})
                contagem[(tls, f)] = 0
    traci.close()
    print(f"Dia {dia} (seed {seed}) coletado")

pd.DataFrame(linhas).to_csv("dados_chegadas.csv", index=False)
print("Salvo em dados_chegadas.csv:", len(linhas), "linhas")
import pandas as pd

# ---------------- HIPÓTESES ----------------
VOLUME_DIA = {                 # veículos por dia que ENTRAM por cada ponta
    "863367578#0": 33000,      # avenida: 3 faixas para carros + 1 exclusiva de ônibus
    "31311731#1":  14000,      # transversal, 3 faixas
    "977886048":   10000,      # transversal, 2 faixas
    "397447445":   10000,      # transversal, 2 faixas
}
DESTINOS = {                   # para onde vai cada entrada (fração)
    "863367578#0": {"863367578#9": 0.85, "31311731#2": 0.05, "392147839#0": 0.05, "773111534#0": 0.05},
    "31311731#1":  {"31311731#2": 0.50, "863367578#9": 0.40, "392147839#0": 0.05, "773111534#0": 0.05},
    "977886048":   {"863367578#9": 0.60, "392147839#0": 0.20, "773111534#0": 0.20},
    "397447445":   {"863367578#9": 0.70, "773111534#0": 0.30},
}
ONIBUS_POR_HORA = 45           # corredor com várias linhas e BRT
PONTOS_ONIBUS = ["bs_0", "bs_2", "bs_3"]   # na ordem em que o ônibus passa
TEMPO_NO_PONTO = 20            # segundos de embarque/desembarque em cada ponto
REDE = "pituba_onibus.net.xml"
# ------------------------------------------------------------------------

def gerar(nome, hora_ini, hora_fim, chuva=False):
    perfil = pd.read_csv("perfil_horario_recife.csv", index_col=0).iloc[:, 0] / 100
    tipo = "carro_chuva" if chuva else "carro"
    rou = f"rotas_{nome}.rou.xml"
    paradas = "".join(f'<stop busStop="{p}" duration="{TEMPO_NO_PONTO}"/>' for p in PONTOS_ONIBUS)
    with open(rou, "w", encoding="utf-8") as f:
        f.write("<routes>\n")
        f.write('  <vType id="carro" vClass="passenger"/>\n')
        f.write('  <vType id="carro_chuva" vClass="passenger" speedFactor="0.85" tau="1.5" minGap="3.0" accel="2.0" decel="3.5"/>\n')
        f.write('  <vType id="onibus" vClass="bus" length="12" guiShape="bus" color="0,0,1"/>\n')
        for h in range(hora_ini, hora_fim):
            ini, fim = h * 3600, (h + 1) * 3600
            for ent, vol_dia in VOLUME_DIA.items():
                for dest, frac in DESTINOS[ent].items():
                    vph = vol_dia * perfil[h] * frac
                    if vph >= 1:
                        f.write(f'  <flow id="{ent}_{dest}_{h}" type="{tipo}" begin="{ini}" end="{fim}" '
                                f'probability="{vph/3600:.4f}" from="{ent}" to="{dest}" '
                                f'departLane="free" departSpeed="max"/>\n')
            f.write(f'  <flow id="bus_{h}" type="onibus" begin="{ini}" end="{fim}" '
                    f'vehsPerHour="{ONIBUS_POR_HORA}" from="863367578#0" to="863367578#9" '
                    f'departLane="best">{paradas}</flow>\n')
        f.write("</routes>\n")

    cfg = f"cenario_{nome}.sumocfg"
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(f"""<configuration>
  <input>
    <net-file value="{REDE}"/>
    <route-files value="{rou}"/>
    <additional-files value="paradas.add.xml"/>
  </input>
  <time>
    <begin value="{hora_ini * 3600}"/>
    <end value="{hora_fim * 3600}"/>
  </time>
</configuration>
""")
    print(f"Gerado: {cfg}  ({hora_ini}h–{hora_fim}h, chuva={chuva})")

if __name__ == "__main__":
    gerar("vale",       2,  4)
    gerar("normal",    14, 16)
    gerar("pico",       6,  9)
    gerar("pico_chuva", 6,  9, chuva=True)
    gerar("dia",        0, 24)
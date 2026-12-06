import os
import pandas as pd
from controlador_pituba import rodar

POLITICAS = ["fixo", "reativo", "preditivo_sem_ia", "preditivo"]
CENARIOS  = ["vale", "normal", "pico", "pico_chuva"]
SEEDS     = [11, 12, 13]                # seeds NOVAS, nunca usadas nos ajustes
ARQ = "resultados/resumo.csv"

feitos = set()
if os.path.exists(ARQ):                 # aproveita o que já rodou e continua de onde parou
    antigo = pd.read_csv(ARQ)
    feitos = set(zip(antigo.politica, antigo.cenario, antigo.seed))

total = len(POLITICAS) * len(CENARIOS) * len(SEEDS)
n = 0
for seed in SEEDS:
    for cenario in CENARIOS:
        for politica in POLITICAS:
            n += 1
            if (politica, cenario, seed) in feitos:
                print(f"[{n}/{total}] {politica:10s} {cenario:11s} seed {seed}: já feito")
                continue
            res = rodar(politica, cenario, seed)
            pd.DataFrame([res]).to_csv(ARQ, mode="a", header=not os.path.exists(ARQ), index=False)
            print(f"[{n}/{total}] {politica:10s} {cenario:11s} seed {seed}: "
                  f"carros {res['carros_atraso']} s | ônibus {res['onibus_atraso']} s", flush=True)
print("Concluído:", ARQ)
import pandas as pd, joblib
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

HORIZONTE = 5   # minutos à frente

df = pd.read_csv("dados_chegadas.csv")
df = df[df.minuto < 1440].copy()
df["avenida"] = (df.grupo == "avenida").astype(int)
df["tls_id"] = df.tls.astype("category").cat.codes
df = df.sort_values(["dia", "tls", "grupo", "minuto"])
g = df.groupby(["dia", "tls", "grupo"])["chegadas"]

# ALVO: chegadas nos próximos 5 minutos (do minuto atual até 4 minutos à frente)
df["alvo"] = g.transform(lambda s: s[::-1].rolling(HORIZONTE).sum()[::-1])

# VARIÁVEIS: só o passado (até o minuto anterior)
df["ult_5"]  = g.transform(lambda s: s.shift(1).rolling(5).sum())
df["ult_15"] = g.transform(lambda s: s.shift(1).rolling(15).sum())
df["ult_60"] = g.transform(lambda s: s.shift(1).rolling(60).sum())
df = df.dropna()

X = ["hora", "minuto", "avenida", "tls_id", "ult_5", "ult_15", "ult_60"]

treino, teste = df[df.dia <= 3], df[df.dia == 4]
print(f"Treino: {len(treino)} linhas (dias 1–3) | Teste: {len(teste)} linhas (dia 4)")

modelo = RandomForestRegressor(n_estimators=200, max_depth=10, min_samples_leaf=5,
                               random_state=42, n_jobs=-1)
modelo.fit(treino[X], treino.alvo)
prev = modelo.predict(teste[X])

base_5  = teste.ult_5                       # "os próximos 5 min serão iguais aos últimos 5"
base_15 = teste.ult_15 / 3                  # média dos últimos 15 min, escalada para 5 min
resultados = pd.DataFrame({
    "Modelo": ["Random Forest", "Baseline: últimos 5 min", "Baseline: média últimos 15 min"],
    "MAE (veíc/5 min)": [mean_absolute_error(teste.alvo, prev),
                         mean_absolute_error(teste.alvo, base_5),
                         mean_absolute_error(teste.alvo, base_15)],
    "R²": [r2_score(teste.alvo, prev), r2_score(teste.alvo, base_5), r2_score(teste.alvo, base_15)]}).round(3)
print(resultados.to_string(index=False))
print(f"\nChegadas médias em 5 min no teste: {teste.alvo.mean():.1f} veículos")

print("\nImportância das variáveis:")
print(pd.Series(modelo.feature_importances_, index=X).sort_values(ascending=False).round(3).to_string())

joblib.dump({"modelo": modelo, "variaveis": X, "horizonte": HORIZONTE,
             "tls_codigos": {t: i for i, t in enumerate(df.tls.astype("category").cat.categories)}},
            "modelo_chegadas.joblib")
print("\nModelo salvo em modelo_chegadas.joblib")
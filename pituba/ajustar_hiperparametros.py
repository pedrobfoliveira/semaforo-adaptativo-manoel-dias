import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.metrics import mean_absolute_error

df = pd.read_csv("dados_chegadas.csv")
df = df[df.minuto < 1440].copy()
df["avenida"] = (df.grupo == "avenida").astype(int)
df["tls_id"] = df.tls.astype("category").cat.codes
df = df.sort_values(["dia", "minuto", "tls", "grupo"])
g = df.groupby(["dia", "tls", "grupo"])["chegadas"]
df["alvo"]   = g.transform(lambda s: s[::-1].rolling(5).sum()[::-1])
df["ult_5"]  = g.transform(lambda s: s.shift(1).rolling(5).sum())
df["ult_15"] = g.transform(lambda s: s.shift(1).rolling(15).sum())
df["ult_60"] = g.transform(lambda s: s.shift(1).rolling(60).sum())
df = df.dropna()
X = ["hora", "minuto", "avenida", "tls_id", "ult_5", "ult_15", "ult_60"]

treino, teste = df[df.dia <= 3], df[df.dia == 4]

grade = {"n_estimators": [100, 200, 300],
         "max_depth": [8, 10, 12],
         "min_samples_leaf": [1, 5, 10]}

busca = GridSearchCV(RandomForestRegressor(random_state=42, n_jobs=-1), grade,
                     cv=TimeSeriesSplit(n_splits=3),
                     scoring="neg_mean_absolute_error", n_jobs=-1,
                     return_train_score=True)
busca.fit(treino[X], treino.alvo)

res = pd.DataFrame(busca.cv_results_)
tabela = pd.DataFrame({
    "arvores": res.param_n_estimators.astype(str),
    "folha_min": res.param_min_samples_leaf.astype(str),
    "profundidade": res.param_max_depth.astype(str),
    "MAE_treino": (-res.mean_train_score).round(2),
    "MAE_validacao": (-res.mean_test_score).round(2)})
tabela["diferenca"] = (tabela.MAE_validacao - tabela.MAE_treino).round(2)
print(tabela.to_string(index=False))
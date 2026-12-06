import os, sys, subprocess
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib

REDE_ENTRADA = "pituba.net.xml"
REDE_TEMP    = "pituba_dividida.net.xml"
REDE_SAIDA   = "pituba_onibus.net.xml"
AVENIDA = "863367578"
FAIXA = 0             # faixa mais à direita = faixa de ônibus
TRECHO_LIVRE = 50     # metros finais antes do cruzamento em que carros podem entrar para virar

# 1) Achar os trechos da avenida que têm conversão à direita saindo da faixa de ônibus
net = sumolib.net.readNet(REDE_ENTRADA)
com_conversao = []
for e in net.getEdges():
    if not e.getID().startswith(AVENIDA):
        continue
    for destino, conexoes in e.getOutgoing().items():
        if not destino.getID().startswith(AVENIDA) and any(c.getFromLane().getIndex() == FAIXA for c in conexoes):
            com_conversao.append(e.getID())
            break
print("Trechos com conversão à direita:", com_conversao)

# 2) Dividir esses trechos: os últimos TRECHO_LIVRE metros viram um trecho separado ("_conv")
with open("faixa_onibus_divisao.edg.xml", "w", encoding="utf-8") as f:
    f.write("<edges>\n")
    for eid in com_conversao:
        f.write(f'  <edge id="{eid}"><split pos="-{TRECHO_LIVRE}" idBefore="{eid}" idAfter="{eid}_conv"/></edge>\n')
    f.write("</edges>\n")
subprocess.run(["netconvert", "-s", REDE_ENTRADA, "-e", "faixa_onibus_divisao.edg.xml",
                "-o", REDE_TEMP], check=True)

# 3) Faixa da direita só de ônibus, EXCETO nos trechos finais "_conv"
net2 = sumolib.net.readNet(REDE_TEMP)
with open("faixa_onibus.edg.xml", "w", encoding="utf-8") as f:
    f.write("<edges>\n")
    for e in net2.getEdges():
        if e.getID().startswith(AVENIDA) and not e.getID().endswith("_conv"):
            f.write(f'  <edge id="{e.getID()}"><lane index="{FAIXA}" allow="bus"/></edge>\n')
    f.write("</edges>\n")
subprocess.run(["netconvert", "-s", REDE_TEMP, "-e", "faixa_onibus.edg.xml",
                "-o", REDE_SAIDA], check=True)

print(f"\nRede salva em {REDE_SAIDA}")
print("Trechos onde carros podem usar a faixa da direita para virar:",
      [e + "_conv" for e in com_conversao])
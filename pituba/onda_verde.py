import os, sys, shutil, math
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib
import xml.etree.ElementTree as ET

REDE = "pituba.net.xml"
ORDEM = ["348420366", "348425196", "348416319"]   # sentido do trânsito na avenida
VELOCIDADE = 60 / 3.6                             # m/s (limite da avenida)
CICLO = 90                                        # 40 + 5 + 40 + 5 segundos

net = sumolib.net.readNet(REDE)
pos = [net.getNode(n).getCoord() for n in ORDEM]

offsets, acumulado = {ORDEM[0]: 0}, 0.0
for i in range(1, len(ORDEM)):
    dist = math.dist(pos[i - 1], pos[i])
    acumulado += dist / VELOCIDADE                # tempo de viagem até este semáforo
    offsets[ORDEM[i]] = round(acumulado) % CICLO
    print(f"{ORDEM[i-1]} -> {ORDEM[i]}: {dist:.0f} m, {dist/VELOCIDADE:.1f} s")

shutil.copy(REDE, "pituba_backup.net.xml")       # backup antes de alterar
arvore = ET.parse(REDE)
for tl in arvore.getroot().iter("tlLogic"):
    if tl.get("id") in offsets:
        # no SUMO, offset positivo atrasa o início do programa
        # (o sinal verde começa X segundos depois do primeiro semáforo)
        tl.set("offset", str(offsets[tl.get("id")]))
        arvore.write(REDE, encoding="UTF-8", xml_declaration=True)
print("Offsets aplicados:", offsets)
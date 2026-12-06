import os, sys, shutil, subprocess
sys.path.append(os.path.join(os.environ["SUMO_HOME"], "tools"))
import sumolib

REDE = "pituba.net.xml"
TRECHO = "863367578#0"
MANTER = 50          # metros do #0 que ficam (os mais próximos do 1º semáforo)

net = sumolib.net.readNet(REDE)
comprimento = net.getEdge(TRECHO).getLength()
print(f"{TRECHO} tem {comprimento:.0f} m; vai ficar com {MANTER} m")

shutil.copy(REDE, "pituba_antes_do_corte.net.xml")      # backup
with open("corte.edg.xml", "w", encoding="utf-8") as f:
    f.write(f'<edges>\n  <edge id="{TRECHO}"><split pos="{comprimento - MANTER:.1f}" '
            f'idBefore="{TRECHO}_removido" idAfter="{TRECHO}"/></edge>\n</edges>\n')
subprocess.run(["netconvert", "-s", REDE, "-e", "corte.edg.xml", "-o", "temp.net.xml"], check=True)
subprocess.run(["netconvert", "-s", "temp.net.xml", "--remove-edges.explicit", f"{TRECHO}_removido",
                "--remove-edges.isolated", "-o", REDE], check=True)
os.remove("temp.net.xml")

n2 = sumolib.net.readNet(REDE)
for e in n2.getEdges():
    if e.getID().startswith("863367578"):
        print(f"  {e.getID():15s} {e.getLength():.0f} m")
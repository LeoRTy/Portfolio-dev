import sys, numpy as np
exec(open(__file__.replace("explode.py","render.py")).read().split("import sys\nout=sys.argv[1]")[0])
OFF = {"base":(0,0,-25),"placa":(0,-12,-25),"placa_texto":(0,-16,-25),"bota_E":(-6,0,-10),"bota_D":(6,0,-10),
       "calca":(0,0,0),"camiseta":(0,0,18),"estampa":(0,-10,18),"cabeca":(0,0,42),"oculos":(0,-22,42),
       "olho_E":(0,-10,42),"olho_D":(0,-10,42),"pupila_E":(0,-16,42),"pupila_D":(0,-16,42),
       "sobrancelha_E":(0,-10,44),"sobrancelha_D":(0,-10,44),"boca":(0,-8,42),"dentes":(0,-13,42),"lingua":(0,-13,42),
       "braco_D":(-14,0,18),"braco_E":(14,0,18),"luva_D":(-24,-2,24),"luva_E":(24,-6,14),"protetor":(-24,-10,6)}
for n in list(P): P[n]=P[n].translate(OFF.get(n,(0,0,0)))
render(-30,10,sys.argv[1]+"/explodido.png",W=1000,H=1300)

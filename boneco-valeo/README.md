# Boneco "Contratadas" — peças coloridas com encaixe por pressão

Boneco de ~18 cm (com base), separado **por cor**. Cada peça encaixa na vizinha com **pino em "D"**
(não gira, só entra numa posição) e **folga de 0,10 mm por lado** → entra justo, com um pouco de
pressão, e depois é só colar.

![frente](previews/frente.png)
![explodido](previews/explodido.png)

## Arquivos (pasta `saida/`)

### ⭐ Projetos prontos (Anycubic Slicer Next / OrcaSlicer / Bambu Studio)

| arquivo | o que tem |
|---|---|
| **`PROJETO_pecas_coloridas.3mf`** | impressora **Kobra S1 0,4** + **10 filamentos PLA já com as cores** + **10 mesas, uma por cor**, com as peças já pintadas e deitadas para imprimir. A mesa "Dourado + texto preto" troca sozinha para o preto em 1,8 mm, e as letras da placa saem pretas. |
| **`PROJETO_boneco_montado.3mf`** | o boneco montado e todo colorido, só para ver (não é para imprimir assim) |

Ao abrir, escolha **"Abrir como projeto"**. Em cada mesa, na hora de enviar para o ACE Pro, ligue o
filamento da mesa ao slot que tem aquela cor.

| slot | cor | slot | cor |
|---|---|---|---|
| 1 | Verde claro | 6 | Verde escuro |
| 2 | Branco | 7 | Dourado |
| 3 | Preto | 8 | Transparente |
| 4 | Azul claro | 9 | Vinho |
| 5 | Marrom | 10 | Rosa |

Para regerar: `python3 projeto_orca.py` (usa os perfis da Kobra S1 em `perfis_kobra_s1/`, tirados do OrcaSlicer).

### Arquivos simples

| arquivo | para que serve |
|---|---|
| `boneco_montado.3mf` | boneco montado, cada peça já com a cor — só para conferir |
| `boneco_todas_pecas.3mf` | todas as peças já deitadas na posição de impressão (cabe na mesa 250×250) |
| `pecas_<cor>.3mf` | uma mesa por cor → imprime cada cor de uma vez, sem trocar filamento |
| `stl/*.stl` | cada peça separada, já na posição de impressão |

## Cores / peças

| cor | peças |
|---|---|
| Marrom (madeira) | base |
| Dourado | placa (texto em relevo — ver abaixo) |
| Preto | 2 botas · texto da placa (troca de cor) |
| Azul claro | calça |
| Branco | camiseta · 2 luvas · 2 olhos · dentes |
| Verde claro | cabeça (com pescoço) · 2 braços · protetor auricular |
| Verde escuro | estampa "Valeo / CONTRA TADAS" · 2 pupilas · 2 sobrancelhas |
| Transparente | óculos (PETG ou PLA transparente) |
| Vinho | boca |
| Rosa | língua |

## Configuração sugerida — Anycubic Kobra S1 / bico 0,4 / PLA

- Altura de camada: **0,12 mm** (cabeça, luvas, braços, olhos, letras) · **0,16–0,20 mm** (base, botas, calça, camiseta)
- Paredes: 3 · Preenchimento: 15 % (giroide) · Costura: "alinhada" atrás
- **Compensação de pé de elefante: 0,1 mm (deixe ligada)** — os furos já têm chanfro de entrada
- Suporte **em árvore (tree), só tocando a mesa**:
  - precisa: cabeça (queixo), camiseta (mangas), braços, luvas, protetor auricular
  - não precisa: base, botas, calça, placa, olhos, pupilas, sobrancelhas, boca, dentes, língua, estampa, óculos
- Placa: imprime de **face para cima**. A placa tem 1,6 mm e o texto fica em cima. No fatiador, adicione
  **troca de filamento na camada de 1,6 mm** (botão "+" na barra de camadas) → dourado embaixo e letras pretas,
  sem colar nada.

> Antes de imprimir tudo, imprima **uma bota e a base** e teste o encaixe.
> Muito duro → lixe de leve o lado reto do pino. Muito folgado → uma gota de cola resolve.
> Se quiser outra folga, mude `CLR` no começo de `gerar_boneco.py` (ex.: 0.15) e rode de novo.

## Montagem (de baixo para cima)

1. **Placa** no rebaixo da frente da base (cola).
2. **Botas** nos 2 pinos da base.
3. **Calça**: os furos das pernas entram nos pinos das botas.
4. **Camiseta**: o furo de baixo entra no pino da cintura da calça.
5. **Cabeça**: o furo do pescoço entra no pino da gola.
6. **Braços**: o pino do ombro entra na manga; a **luva** entra no pino do punho
   (braço levantado = lado esquerdo de quem olha).
7. **Protetor auricular**: o pino da cordinha entra por baixo da luva levantada.
8. **Detalhes do rosto**: olhos (+ pupilas), sobrancelhas, boca (+ dentes e língua) — cada um tem seu
   rebaixo no formato exato; uma gotinha de cola instantânea.
9. **Estampa**: cada letra tem seu rebaixo na camiseta (pinça + cola instantânea).
10. **Óculos** por último: os 2 pinos laterais entram nas têmporas.

| encaixe | pino (raio × comprimento) |
|---|---|
| base → botas | 3,2 × 5 mm |
| botas → calça | 3,0 × 7 mm |
| calça → camiseta | 4,5 × 8 mm |
| camiseta → cabeça | 2,6 × 6 mm |
| braço → manga | 2,0 × 5 mm |
| braço → luva | 1,85 × 4,5 mm |
| óculos → cabeça | 1,15 × 3,5 mm |
| protetor → luva | 1,0 mm |

## Regerar

```bash
pip install manifold3d numpy matplotlib
python3 gerar_boneco.py
```

O script confere sozinho que nenhuma peça invade a outra e que cada peça sai fechada (manifold).

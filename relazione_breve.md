# MultiRobotGrid — Relazione riassuntiva

**Corso:** Intelligent Models

## Il problema

Una serie di robot, in numero e posizioni decisi dallo stato iniziale, si muove in
una griglia rettangolare M×N definita dalla mappa. Ogni cella della griglia è
**bianca** (percorribile) o **nera** (muro invalicabile). I robot si muovono nelle
quattro direzioni cardinali (Nord, Sud, Est, Ovest) e possono raccogliere
(`get`) o depositare (`put`) un oggetto solo quando si trovano nella stessa cella.
Ogni robot trasporta al massimo **due entità** contemporaneamente.

I robot stessi sono trattati come oggetti: un robot può afferrare un altro robot,
ma il robot afferrato non può eseguire azioni finché è trasportato. Il problema
prevede anche che ci siano oggetti inerti da consegnare. Il **goal** è raggiunto
quando ogni entità (robot e oggetto) occupa la propria cella obiettivo e non è
trasportata da nessuno.

Le azioni disponibili sono:

| Azione | Descrizione |
|---|---|
| `move N/S/E/W` | Sposta un robot di una cella in direzione cardinale |
| `get` | Raccoglie un'entità presente nella stessa cella |
| `put` | Deposita un'entità trasportata nella cella corrente |

Il costo di ciascuna azione è configurabile dall'interfaccia grafica prima
dell'esecuzione. Nei test riportati sono stati usati i valori `move=5`,
`get=1`, `put=1`, scelti per riflettere un'asimmetria realistica: lo
spostamento fisico è l'azione più dispendiosa, mentre la manipolazione è
più rapida.

## Algoritmi implementati

- **BFS**: ricerca per livelli con coda FIFO. Trova soluzioni con il
  minor numero di azioni, ma non garantisce il minor costo con costi
  non uniformi.
- **IDS**: Iterative Deepening Search, combina il basso uso di memoria di
  DFS con la proprietà di ottimalità di BFS.
- **A***: Best First Search con `f(n) = g(n) + h(n)`. Garantisce
  ottimalità rispetto al costo se l'euristica è ammissibile.

## Euristiche

- **h1** (geometrica): massima distanza Manhattan tra entità e goal.
- **h2** (geometrica): per ogni oggetto, somma di Manhattan(robot più
  vicino → oggetto) + Manhattan(oggetto → goal).
- **h3** (non geometrica, problema rilassato): costo minimo delle azioni atomiche
  obbligatorie residue — per ogni oggetto a terra fuori posto somma `get + put`,
  per ogni oggetto già trasportato somma `put`, per ogni robot non al goal somma
  almeno un `move`.
- **hmax(h1, h2)** e **hmax(h2, h3)**: massimo tra due euristiche, per
  combinare informazioni complementari.

## Risultati principali

**Scenario baseline (6×6, 1 robot, 1 oggetto)** — tutti ottengono il
costo ottimo (82) in pochi millisecondi. BFS è la più rapida in tempo,
A* con `hmax(h1,h2)` esplora il minor numero di nodi.

**Scenario stress (5×5, 2 robot, 2 oggetti)** — il branching
combinatorio fa esplodere lo spazio degli stati:

| Algoritmo | Tempo | Nodi espansi |
|---|---|---|
| BFS | 23.19 s | 430'329 |
| A* hmax(h2,h3) | timeout (>600 s) | 12'463 |

A* esplora **35 volte meno nodi** di BFS, ma nella versione didattica
paga un sovraccarico per nodo che impedisce di vedere il vantaggio nel
tempo. In una versione ottimizzata A* termina lo stesso scenario in
circa 4 secondi.

## Considerazioni chiave

1. **La griglia non è il vero problema.** Lo scenario 4 del progetto
   (8×8 con muri, 1 robot, 1 oggetto) è più rapido del 5×5 con 4
   entità: la complessità dipende dallo *spazio degli stati
   raggiungibili*, che scala con il numero di entità, non con la
   dimensione della griglia. I muri neri sono alleati della performance.

2. **BFS non è sempre ottimale.** Trova il percorso con meno azioni,
   non con il costo minore. Su istanze sufficientemente complesse le
   due quantità divergono: in test su griglia 6×6 con 2 robot e 2
   oggetti, A* ha trovato soluzioni con costo 113 dove BFS si fermava
   a 116.

3. **Le euristiche tagliano i nodi, non il tempo per nodo.** A* esplora
   molti meno nodi grazie alla potatura euristica, ma il calcolo
   dell'euristica stessa costa. Il profiling mostra che il 96% del
   tempo di A* nella versione didattica è speso a calcolare h2 e h3.

4. **`hmax(h2, h3)` è la combinazione più efficace.** Unisce una
   euristica geometrica (distanza spaziale) e una non geometrica
   (costo strutturale delle azioni obbligatorie), coprendo dimensioni
   ortogonali del problema. È la configurazione che esplora meno nodi
   sui problemi non triviali.

## Conclusione

Il confronto sperimentale ha mostrato concretamente i limiti di BFS sul
branching combinatorio e i vantaggi strutturali di A*: ottimalità
garantita rispetto al costo, scalabilità sul numero di entità, e
flessibilità nella scelta dell'euristica più adatta al dominio. La
ricerca informata diventa indispensabile non appena il problema esce
dal regime "giocattolo" e si avvicina a istanze realistiche.

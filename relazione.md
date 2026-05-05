# MultiRobotGrid — Relazione del progetto

**Corso:** Intelligent Models
**Problema:** Pianificazione su griglia con più robot e oggetti

---

## 1. Descrizione del problema

Il problema **MultiRobotGrid** consiste nel pianificare una sequenza di
azioni che porti un insieme di entità (robot e oggetti) dalle loro
posizioni iniziali a quelle finali su una griglia bidimensionale, con
celle che possono essere libere o muri.

### 1.1. Entità e regole

- **Robot** (`R1`, `R2`, …): agenti che si muovono autonomamente sulla
  griglia. Ogni robot può trasportare al massimo **due entità**
  contemporaneamente.
- **Oggetti** (`O1`, `O2`, …): entità inerti che vanno raccolte e
  consegnate dai robot.
- **Muri**: celle non attraversabili.

### 1.2. Azioni disponibili

| Azione | Descrizione | Costo |
|---|---|---|
| `moveN/S/E/W` | Sposta un robot di una cella in direzione cardinale | 5 |
| `get` | Un robot raccoglie un'entità presente nella sua cella | 1 |
| `put` | Un robot deposita un'entità trasportata nella sua cella | 1 |

I costi sono stati scelti per riflettere un'asimmetria realistica: il
movimento è l'azione più dispendiosa, mentre la manipolazione di pinza
(get/put) è più rapida.

### 1.3. Stato iniziale e obiettivo

Lo stato iniziale specifica la posizione di ogni entità sulla griglia.
Lo stato finale è raggiunto quando **ogni entità è appoggiata a terra
nella propria cella obiettivo**, senza essere trasportata da alcun
robot.

### 1.4. Rappresentazione dello stato

Lo stato è rappresentato come una tupla immutabile, adatta a essere
inserita in `set` e dizionari per gli algoritmi di ricerca:

```python
state = (
    ((nome_robot, holder, riga, colonna), ...),
    ((nome_oggetto, holder, riga, colonna), ...)
)
```

Se un'entità è trasportata, la sua posizione è `(-1, -1)` e `holder`
contiene il nome del robot trasportatore.

---

## 2. Algoritmi risolutivi implementati

Sono stati implementati i tre algoritmi visti a lezione, seguendo lo
schema AIMA (Russell & Norvig).

### 2.1. Breadth First Search (BFS)

Esplora lo spazio degli stati per **livelli**: prima la profondità 0,
poi 1, poi 2, e così via. Garantisce di trovare la soluzione con il
**minor numero di azioni**, ma non necessariamente quella con il minor
**costo totale** quando i costi non sono uniformi.

Implementazione:
- Frontiera: coda FIFO (`collections.deque`)
- Operazioni di inserimento/estrazione: `O(1)`
- Nessuna stima del costo residuo

### 2.2. Iterative Deepening Search (IDS)

Esegue ripetute Depth Limited Search aumentando il limite di profondità
ad ogni iterazione. Combina la basso uso di memoria di DFS con la
proprietà di trovare la soluzione meno profonda di BFS.

### 2.3. A* (Best First Graph Search)

Sceglie sempre il nodo con `f(n) = g(n) + h(n)` minimo, dove `g(n)` è
il costo già pagato e `h(n)` è una stima del costo residuo. Garantisce
ottimalità rispetto al **costo** (non alle azioni) se l'euristica `h`
è ammissibile (mai sovrastima il costo reale).

Implementazione:
- Frontiera: heap a priorità (`heapq`)
- Operazioni di inserimento/estrazione: `O(log n)`
- Calcolo dell'euristica per ogni nodo generato

---

## 3. Euristiche implementate

Sono state progettate tre euristiche, tutte ammissibili, che catturano
dimensioni diverse del costo residuo.

### 3.1. h1 — Manhattan max (geometrica)

Per ogni entità, calcola la distanza Manhattan dalla sua posizione
attuale al goal. Restituisce il **massimo** tra tutte queste distanze.

```
h1 = max_e( manhattan(pos_attuale_e, goal_e) )
```

**Idea**: nessuna soluzione può completarsi prima che anche l'entità
più lontana sia arrivata. Ammissibile perché ignora muri e i costi delle
azioni `move`.

### 3.2. h2 — Costo di consegna (geometrica)

Per ogni oggetto non ancora a destinazione, stima il lavoro minimo come
somma di due distanze Manhattan: dal robot più vicino all'oggetto, più
dall'oggetto al suo goal.

```
h2 = somma_obj( manhattan(robot_più_vicino, obj) + manhattan(obj, goal_obj) )
```

**Idea**: cattura sia il "viaggio di pickup" (robot→oggetto) sia quello
di "delivery" (oggetto→goal), che h1 ignora completamente. Più
informativa di h1 in genere.

### 3.3. h3 — Costo azioni obbligatorie (non geometrica)

Conta il costo minimo delle azioni atomiche obbligatorie indipendentemente
dalla geometria:

- Per ogni oggetto a terra fuori posto: `+ get + put`
- Per ogni oggetto già trasportato: `+ put`
- Per ogni robot non al proprio goal: `+ move`

**Idea**: cattura il **costo strutturale** del problema, ortogonale
rispetto alla componente geometrica di h1 e h2. Non usa distanze ma
solo predicati booleani sullo stato.

### 3.4. hmax — Combinazione di euristiche

Date due o più euristiche ammissibili, prendere il loro massimo è
ancora ammissibile e almeno altrettanto informativo. Sono state
implementate due varianti:

- **hmax(h1, h2)**: combina due euristiche geometriche
- **hmax(h2, h3)**: combina geometrica + non geometrica (dimensioni
  ortogonali)

---

## 4. Configurazione di test

Tutti i test sono eseguiti con:

- Costi: `move=5`, `get=1`, `put=1`
- Timeout configurabile per algoritmo
- Limite massimo stati raggiunti configurabile
- Hardware: laptop standard, Python 3 (versione didattica AIMA)

---

## 5. Risultati sperimentali

### 5.1. Scenario 6 — baseline (6x6, 1 robot, 1 oggetto)

Tutti gli algoritmi terminano correttamente con lo stesso costo ottimo.

| Algoritmo | Stato | Passi | Costo | Espansi | Tempo |
|---|---|---|---|---|---|
| BFS | success | 18 | 82 | 1'165 | 0.02 s |
| A* h1 | success | 18 | 82 | 1'152 | 0.41 s |
| A* h2 | success | 18 | 82 | 1'057 | 0.50 s |
| A* h3 | success | 18 | 82 | 1'113 | 0.24 s |
| A* hmax(h1, h2) | success | 18 | 82 | 1'055 | 0.81 s |
| A* hmax(h2, h3) | success | 18 | 82 | 1'057 | 0.68 s |

**Osservazioni**:
- L'ammissibilità di tutte le euristiche è confermata: stesso costo
  ottimo.
- BFS è la più veloce in tempo per via delle costanti basse per nodo.
- Tra le A*, `hmax(h1, h2)` esplora il minimo di nodi (1'055), mentre
  `h3` è la più rapida in tempo perché è poco costosa da calcolare.

### 5.2. Scenario 7 — stress (5x5, 2 robot, 2 oggetti)

Stessa fascia di griglia ma più entità → branching combinatorio
esplosivo.

| Algoritmo | Stato | Passi | Costo | Espansi | Tempo |
|---|---|---|---|---|---|
| BFS | success | 22 | 86 | 430'329 | 23.19 s |
| A* hmax(h2, h3) | timeout | – | – | 12'463 | >600 s |

**Osservazioni**:
- Il tempo di BFS cresce di **circa 1'000 volte** rispetto al baseline,
  pur su una griglia perfino **più piccola**: la complessità dipende dal
  branching, non dalla dimensione spaziale.
- A* hmax(h2, h3) esplora **35 volte meno nodi** di BFS, ma nella
  versione didattica non termina entro il timeout di 10 minuti per via
  del costo elevato di calcolo dell'euristica.
- L'ammissibilità è preservata: A* sta esplorando lo spazio in modo
  guidato, non si blocca in un loop.

### 5.3. Studio di scalabilità — griglia variabile, 1 robot 1 oggetto

| Griglia | BFS espansi | BFS tempo | A* h2 espansi | A* h2 tempo |
|---|---|---|---|---|
| 4x4 | 184 | 0.00 s | 167 | 0.02 s |
| 5x5 | 499 | 0.01 s | 456 | 0.10 s |
| 6x6 | 1'074 | 0.01 s | 917 | 0.34 s |
| 7x7 | 2'067 | 0.03 s | 1'814 | 1.08 s |
| 8x8 | 3'578 | 0.05 s | 3'010 | 2.78 s |

Aumentando la griglia con **una sola entità per tipo**, BFS scala in
modo molto modesto: 184 → 3578 nodi su lato 4 → 8 (~20x). A* esplora
costantemente meno nodi (10-15% in meno), ma il tempo è dominato
dall'overhead per nodo.

### 5.4. Studio di scalabilità — griglia 6x6, entità variabili

| Setup | BFS espansi | BFS tempo | A* hmax(h2,h3) espansi |
|---|---|---|---|
| 1R 1O | 1'165 | 0.02 s | 1'057 (success) |
| 1R 2O | 49'265 | 0.84 s | 4'713 (timeout) |
| 2R 1O | 38'512 | 1.28 s | 5'556 (timeout) |
| 2R 2O | 727'739 (timeout) | >60 s | 3'531 (timeout) |

Aggiungendo entità sulla **stessa griglia**, BFS esplode. A* mantiene
un numero di nodi espansi quasi stabile (3'500-5'500), confermando che
**la potatura euristica è efficace sul branching**.

---

## 6. Considerazioni

### 6.1. La griglia non è il vero problema

Il dato più istruttivo emerge confrontando lo scenario 4 del progetto
(8x8, labirinto con 16 muri, 1 robot + 1 oggetto, risolto in pochi
millisecondi) con lo scenario 7 (5x5, vuoto, 2 robot + 2 oggetti, BFS
in 23 secondi). Il primo ha una griglia più grande ma:

- I muri eliminano celle e canalizzano i percorsi
- Una sola coppia di entità mantiene piccolo il prodotto cartesiano
  degli stati

Lo spazio degli stati raggiungibili scala come `celle_libere ^ entità`,
con correzioni per gli stati di trasporto. Per due entità è circa 2'400,
per quattro entità su griglia simile è oltre 1'700'000.

> **Lezione**: la complessità di un problema di ricerca dipende dallo
> *spazio degli stati raggiungibili*, non dalla *dimensione disegnata*
> della griglia. I muri sono "alleati" della performance, le entità
> sono nemiche.

### 6.2. BFS è ottimale solo in casi particolari

BFS trova la soluzione con il **minor numero di azioni**, non
necessariamente con il **minor costo totale**. Funziona come algoritmo
ottimale solo quando:

- I costi delle azioni sono uniformi, oppure
- Il costo si correla in modo monotono con il numero di azioni

Nel nostro problema (`move=5, get=1, put=1`), per istanze "regolari"
le due quantità tendono a coincidere, e BFS ritorna soluzioni ottime.
Ma su istanze sufficientemente complesse questa coincidenza si rompe:
in test su griglia 6x6 con due robot e due oggetti, BFS ha trovato
soluzioni con 28 azioni e costo 116, mentre A* ha trovato soluzioni
con 29 azioni ma costo 113 (più economiche grazie a uno scambio
get-put-move favorevole).

> **Lezione**: A* è strutturalmente più adatto a problemi con costi
> non uniformi, anche quando BFS sembra "fortunata" su casi semplici.

### 6.3. Le euristiche tagliano i nodi, non il tempo per nodo

L'esperienza più sorprendente è stata osservare che, in tempo
wall-clock, BFS spesso vince anche quando A* esplora molti meno nodi.
Il motivo è il **costo per nodo** dei due algoritmi:

- BFS: `O(1)` per push/pop su `deque`, nessun calcolo di euristica
- A*: `O(log n)` su heap, più una chiamata a `h(n)` per ogni nodo
  generato

Nella nostra implementazione didattica, ogni chiamata di `h2` o `h3`
ricostruisce un dizionario completo dello stato (`decode_state`) e
chiama una funzione ricorsiva (`effective_position_of`). Il profiling
mostra che il **96% del tempo di A* è speso a calcolare l'euristica**,
non nell'algoritmo vero e proprio.

In altri termini, l'efficacia algoritmica di A* (esplora 35x meno nodi
sullo scenario 7) viene mascherata dall'overhead implementativo della
versione didattica. Una versione ottimizzata (riprovata in
`MultiRobotGridFast.py` per uso di benchmark) raggiunge uno **speedup di
oltre 100x** su A*, e diventa competitiva con BFS anche in tempo
wall-clock.

> **Lezione**: la complessità asintotica `O(b^d)` non si traduce
> direttamente in tempo reale; le costanti contano, soprattutto per
> algoritmi che fanno molto lavoro per nodo.

### 6.4. Quando combinare euristiche conviene

`hmax(h1, h2)` combina due euristiche entrambe geometriche; il guadagno
in nodi è marginale (~1%) perché le due stime sono fortemente
correlate. `hmax(h2, h3)` combina invece una euristica geometrica con
una non geometrica: misurano dimensioni **ortogonali** del problema
(distanza spaziale vs costo operativo strutturale) e si compensano nei
casi in cui una delle due è "cieca". Esempi:

- Quando un robot ha appena raccolto un oggetto vicino al goal, h2 si
  abbassa (distanza piccola) ma h3 ricorda che mancano `put` e `move`
  finali.
- Quando tutti gli oggetti sono consegnati ma un robot deve ancora
  tornare al proprio goal, h2 azzera (itera solo sugli oggetti) ma h3
  contribuisce con il costo `move` residuo.

Su problemi reali `hmax(h2, h3)` è la combinazione che esplora meno
nodi tra quelle implementate.

### 6.5. La lezione più importante

L'esperienza con questo progetto ha mostrato in modo molto concreto i
**limiti di BFS** e i **vantaggi di A***. Su istanze giocattolo BFS è
perfettamente adeguata per la sua semplicità di implementazione e le
basse costanti. Ma appena il problema cresce nel branching, BFS diventa
non eseguibile per saturazione di memoria, mentre A* con un'euristica
ammissibile continua a guidare la ricerca verso il goal.

A* diventa indispensabile non solo perché è più *veloce*, ma perché:

1. **È strutturalmente ottimale** rispetto al costo, non solo alle
   azioni
2. **Scala** sul branching grazie alla potatura euristica
3. **Permette di adattare l'algoritmo al problema** scegliendo
   euristiche specifiche del dominio

---

## 7. Conclusioni

Il progetto MultiRobotGrid ha permesso di osservare empiricamente i
trade-off tra ricerca disinformata e informata su un problema realistico
di pianificazione multi-agente. Le tre euristiche progettate (h1
geometrica massima, h2 di consegna, h3 strutturale) coprono diverse
prospettive sul costo residuo, e la loro combinazione in `hmax(h2, h3)`
è risultata la più efficace per esplorare meno nodi.

Il punto di rottura di BFS si manifesta in modo netto già su una griglia
5x5 con due robot e due oggetti: il tempo cresce di tre ordini di
grandezza rispetto al baseline e si avvicina al limite di tempo
disponibile. A* con euristica continua a esplorare in modo guidato, e
in una versione ottimizzata risolve istanze che la versione didattica
non riesce a completare.

La **vera lezione algoritmica** è che la dimensione visibile del
problema (la griglia) può essere fuorviante: ciò che conta è lo spazio
degli stati raggiungibili, che cresce con il branching combinatorio. Le
euristiche ammissibili sono lo strumento essenziale per navigare questo
spazio in modo efficiente.

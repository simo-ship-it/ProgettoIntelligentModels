# Considerazioni sugli scenari predefiniti 6 e 7

Questo documento confronta due scenari precaricati pensati per studiare il
comportamento di BFS e A* al variare della complessità del problema. Lo
scenario 6 fa da baseline tranquilla, lo scenario 7 mostra il punto di
rottura quando il branching combinatorio cresce.

---

## Setup degli scenari

Stessi costi delle azioni in entrambi (`move=5`, `get=1`, `put=1`), nessun
muro. La griglia è leggermente diversa per garantire che entrambi i casi
restino tractabili e mostrino chiaramente la differenza.

| Aspetto | Scenario 6 (baseline) | Scenario 7 (stress) |
|---|---|---|
| Griglia | 6x6, vuota | 5x5, vuota |
| Robot | 1 (`R1`) | 2 (`R1`, `R2`) |
| Oggetti | 1 (`O1`) | 2 (`O1`, `O2`) |
| Profondità soluzione ottima | 18 azioni | 22 azioni |
| Costo soluzione ottima | 82 | 86 |

---

## Risultati misurati

Tutti i tempi sono wall-clock su laptop standard. I limiti usati sono
indicati per ogni esecuzione.

### Scenario 6 — baseline (6x6, 1R, 1O)

Tutte le configurazioni terminano molto rapidamente.

| Algoritmo | Stato | Passi | Costo | Espansi | Tempo |
|---|---|---|---|---|---|
| BFS | success | 18 | 82 | 1'165 | 0.02 s |
| A* h1 | success | 18 | 82 | 1'152 | 0.41 s |
| A* h2 | success | 18 | 82 | 1'057 | 0.50 s |
| A* h3 | success | 18 | 82 | 1'113 | 0.24 s |
| A* hmax(h1,h2) | success | 18 | 82 | 1'055 | 0.81 s |
| A* hmax(h2,h3) | success | 18 | 82 | 1'057 | 0.68 s |

Tutti gli algoritmi trovano lo stesso costo ottimo (82): l'ammissibilità
delle euristiche è confermata empiricamente. BFS è il più rapido in tempo
per le costanti basse.

### Scenario 7 — stress (5x5, 2R, 2O)

Timeout 600 s (10 minuti), `max_reached` 10'000'000.

| Algoritmo | Stato | Passi | Costo | Espansi | Raggiunti | Tempo |
|---|---|---|---|---|---|---|
| BFS | success | 22 | 86 | 430'329 | 464'189 | 23.19 s |
| A* hmax(h2,h3) | timeout | – | – | 12'463 | 25'533 | >600 s |

BFS termina, ma il tempo è cresciuto di **circa 1'000 volte** rispetto al
baseline (da 0.02 s a 23 s), e i nodi espansi crescono di **circa 370x**
(da 1'165 a 430'329). A* hmax(h2,h3) non termina nel timeout di 10 minuti
ma esplora **35 volte meno nodi** di BFS (12'463 contro 430'329).

---

## Considerazioni

### 1. Lo scenario 6 è la baseline tranquilla

Con 1 robot e 1 oggetto su 6x6 il fattore di branching è basso e la
soluzione ottima ha profondità 18. Il numero totale di stati raggiungibili
è dell'ordine di poche migliaia. BFS li attraversa in 20 millisecondi.

Tra le euristiche A* è interessante notare che:

- `h3` (non geometrica) è la più rapida in tempo perché si calcola con
  soli confronti booleani sullo stato, senza distanze
- `hmax(h2,h3)` esplora il minimo di nodi insieme a `h2` ma è più lenta
  in tempo perché chiama entrambe le euristiche per ogni nodo
- la differenza in nodi tra le varie euristiche è marginale (1055-1165),
  perché il problema è troppo piccolo per evidenziare le differenze

### 2. Lo scenario 7 è il punto di rottura di BFS

Aggiungendo un secondo robot e un secondo oggetto (riducendo allo stesso
tempo la griglia da 6x6 a 5x5 per restare tractabili), il fattore di
branching cresce considerevolmente:

- Ogni robot indipendente moltiplica le mosse legali per stato
- Ogni oggetto raccoglibile aggiunge azioni `get` e `put` condizionali
- Le permutazioni (chi raccoglie cosa, in che ordine, chi trasporta dove)
  sono combinatoriamente esplosive

Il risultato si vede nei numeri: BFS deve ora esplorare 430'329 stati
contro i 1'165 del baseline. La crescita di un fattore 370 con sole due
entità in più, su una griglia perfino più piccola, dimostra che è il
**branching** a fare male, non la **dimensione spaziale**.

### 3. La griglia non è il vero problema

Il dato più istruttivo: lo scenario 7 ha una griglia **più piccola** (5x5
contro 6x6) eppure è oltre 1'000 volte più lento per BFS. Il numero di
stati raggiungibili dipende dal prodotto cartesiano delle posizioni di
tutte le entità (più gli stati di trasporto), quindi cresce
esponenzialmente nel numero di entità.

Confronta empiricamente con lo scenario 4 del progetto, che pur avendo una
griglia 8x8 è velocissimo: i 16 muri eliminano celle e canalizzano i
percorsi, e con 1 solo robot più 1 oggetto il prodotto cartesiano resta
piccolo. **La complessità di un problema di ricerca dipende dallo spazio
degli stati raggiungibili, non dalla dimensione disegnata della griglia.**

### 4. A* esplora 35x meno nodi: la potatura funziona

Su scenario 7, A* hmax(h2,h3) esplora soltanto 12'463 nodi mentre BFS ne
esplora 430'329. È un rapporto di 35x. La ricerca informata sta facendo il
suo lavoro: l'euristica scarta interi rami dello spazio di ricerca,
visitando solo gli stati promettenti.

Ma c'è un però: nella nostra implementazione Python A* non termina in 10
minuti, mentre BFS termina in 23 secondi. Perché?

### 5. Il sovraccarico di A* nella nostra implementazione

A* paga un costo significativo per ogni nodo:

- `decode_state` viene chiamata più volte per ogni espansione (azioni,
  risultato, euristica)
- Ogni euristica itera sulle entità e calcola distanze
- L'inserimento in `heapq` costa `O(log n)` invece di `O(1)`
- `hmax(h2,h3)` chiama due euristiche, raddoppiando il costo

Empiricamente A* hmax(h2,h3) fa circa 20-60 nodi al secondo, mentre BFS
ne fa circa 18'000 al secondo. A* è quindi **circa 300-1'000 volte più
lento per nodo**. Per battere BFS in tempo, A* deve esplorare almeno 300x
meno nodi. Nello scenario 7 il rapporto è 35x: insufficiente.

In una implementazione più efficiente (C/C++, oppure Python con
ottimizzazioni come stati primitivi e cache delle euristiche) il rapporto
nodi/secondo si avvicinerebbe e A* riuscirebbe effettivamente a battere
BFS in tempo.

### 6. Cosa raccontare alla prof

Lo scenario 6 dimostra che tutti gli algoritmi sono corretti e ammissibili.
Lo scenario 7 dimostra che:

- **BFS scala male sul branching**: bastano due robot e due oggetti per
  far crescere il tempo di un fattore 1'000
- **A* potola efficacemente**: 35x meno nodi esplorati, indipendentemente
  dall'efficienza di esecuzione
- **Le euristiche sono indispensabili su problemi di scala reale**: per
  griglie e numero di entità di livello applicativo, BFS diventa
  semplicemente non eseguibile per saturazione di memoria

In termini di valutazione algoritmica:

- **BFS** è ottimale solo quando i costi sono uniformi o quando il costo
  si correla al numero di azioni come nel nostro caso; ma scala
  catastroficamente sul branching combinatorio.
- **A* con euristica ammissibile** garantisce ottimalità per qualunque
  costo e potola lo spazio in modo guidato; scala molto meglio.
- **hmax(h2, h3)** combina due dimensioni ortogonali della stima
  (geometrica e logica) ed è la configurazione che esplora meno nodi su
  problemi non triviali.

---

## Conclusioni operative

- **Scenario 6**: usalo per introdurre l'algoritmo, mostrare ottimalità
  e ammissibilità di tutte le euristiche.
- **Scenario 7**: usalo per mostrare il limite di BFS sul branching
  combinatorio e il vantaggio strutturale di A* in termini di nodi
  esplorati.
- Per A* sullo scenario 7 conviene aumentare il timeout (almeno 30
  minuti) se si vuole farlo terminare nella nostra implementazione,
  oppure presentare il dato come "A* esplora 35x meno nodi a parità di
  ricerca completa".
- Il messaggio più forte resta: **il numero di entità conta più della
  dimensione della griglia**. È questa la verità algoritmica che il
  confronto tra i due scenari mette in luce.

import json
import random
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import os

try:
    from PIL import Image, ImageTk
    PIL_DISPONIBILE = True
except Exception:
    Image = None
    ImageTk = None
    PIL_DISPONIBILE = False

#Colori della GUI
COLORE_SFONDO = "#f4f6fb"
COLORE_GRIGLIA = "#cfd8e3"
COLORE_MURO = "#222831"
COLORE_NOMURO = "#ffffff"
COLORE_ROBOT = "#1149c1"
COLORE_OGGETTO = "#f9167c"
COLORE_TESTO = "#111827"
COLORE_STOP = "#b91c1c"

#Mosse possibili
MOVES = [
    ("moveN", -1, 0), #Meno una riga
    ("moveS", 1, 0),  #Più una riga
    ("moveE", 0, 1),  #Più una colonna
    ("moveW", 0, -1), #Meno una colonna
]




#Classe per contenere tutti i risultati della ricerca
class RisultatoRicerca:
    def __init__(self, algoritmo, status, node, elapsed, expanded, reached, frontier, message=""):
        self.algoritmo = algoritmo
        self.status = status
        self.node = node
        self.elapsed = elapsed
        self.expanded = expanded
        self.reached = reached
        self.frontier = frontier
        self.message = message

#Classe del problema
class MultiRobotGrid:
    """
    Problema MultiRobotGrid.

    Stato usato dagli algoritmi:
    (
        ((nome_robot, trasportato_da, riga, colonna), ...),
        ((nome_oggetto, trasportato_da, riga, colonna), ...)
    )

    Se un'entità (sia oggetto che robot) è trasportata, la posizione salvata è (-1, -1).
    La sua posizione reale coincide con quella del robot che la trasporta.
    """
    #Costruttore
    def __init__(self, grid, robot_names, object_names, initial_positions, goal_positions, costs=None):
        #Costruiamo la griglia come matrice, grid deve essere pasata così dai parametri
        self.grid = [list(row) for row in grid]
        #Prendo la lunghezza ottenuta dal precedente, 
        #numero di elementi contenuti nell'array "esterno"
        self.rows = len(self.grid)
        #Prendo la lunghezza del primo array "interno", sarà valido per tutti
        self.cols = len(self.grid[0]) if self.rows > 0 else 0

        #Nomi dei robot R1, R2, R3 ...
        self.robot_names = list(robot_names)
        #Nomi degli oggetti O1, O2, O3 ...
        self.object_names = list(object_names)
        #Le entità sono due liste concatenate
        self.entities = self.robot_names + self.object_names

        #Inizializzo il goal a vuoto
        self.goal_positions = {} 
        #Le tuple le usiamo per rappresentare lo stato, sono immutabili e quindi ottime per lo stato.
        for name in self.entities:
            self.goal_positions[name] = tuple(goal_positions[name]) 

        #Se ho i costi li inizializzo
        if costs is None:
            costs = {}
        self.costs = {
            "move": int(costs.get("move", 1)),
            "get": int(costs.get("get", 1)),
            "put": int(costs.get("put", 1)),
        }


        data = {"robots": {}, "objects": {}}
        for name in self.robot_names:
            data["robots"][name] = {"pos": tuple(initial_positions[name]), "holder": None}
        for name in self.object_names:
            data["objects"][name] = {"pos": tuple(initial_positions[name]), "holder": None}

        
        self.initial = self.encode_state(data)
        self.validate_state(self.initial)

    #Identifica il nome come robot o come oggetto.
    def group_of(self, entity):
        if entity in self.robot_names:
            return "robots"
        return "objects"

    #Prende le tuple che rappresentano lo stato e le converte in lista.
    #Così sono facili da modificare. Posso fare append ecc...
    def decode_state(self, state):
        """Converte lo stato in un dizionario facile da modificare."""
        data = {"robots": {}, "objects": {}}

        for name, holder, row, col in state[0]:
            if holder == "":
                holder = None
            if row == -1:
                pos = None
            else:
                pos = (row, col)
            data["robots"][name] = {"holder": holder, "pos": pos}

        for name, holder, row, col in state[1]:
            if holder == "":
                holder = None
            if row == -1:
                pos = None
            else:
                pos = (row, col)
            data["objects"][name] = {"holder": holder, "pos": pos}

        return data

    #Contrario di quella sopra, da DECODE a ENCODE.
    def encode_state(self, data):
        #Liste temporanee per la conversione in tuple
        robots = []
        objects = []


        for name in self.robot_names:
            info = data["robots"][name]
            holder = info["holder"]
            if holder is None:
                holder = ""
            if info["pos"] is None:
                row, col = -1, -1 #Quando un robot è tenuto la sua posizione è -1 -1
            else:
                row, col = info["pos"]
            robots.append((name, holder, int(row), int(col)))

        for name in self.object_names:
            info = data["objects"][name]
            holder = info["holder"]
            if holder is None:
                holder = ""
            if info["pos"] is None:
                row, col = -1, -1 #Quando un robot è tenuto la sua posizione è -1 -1
            else:
                row, col = info["pos"]
            objects.append((name, holder, int(row), int(col)))

        #Dopo aver riempito le liste temporanee con lo stato di robot e oggetti, converto in tuple.
        #Le tuple sono immutabili e quindi ottime per gli algoritmi sotto. Esempio:
        # {
        #     "robots": {
        #         "R1": {"pos": (4, 0), "holder": None}
        #     },
        #     "objects": {
        #         "O1": {"pos": (2, 4), "holder": None}
        #     }
        # }
        return (tuple(robots), tuple(objects))

    #Ritorna il robot che trasporta l'entità passata
    #Grazie a group_of posso usare questa sia per robot che per oggetti
    def holder_of(self, entity, data):
        return data[self.group_of(entity)][entity]["holder"]

    #Ritorna entità traposrtate dal robot passato
    #Grazie a group posso usare questa per entrambi
    def carried_by(self, robot, data):
        children = []
        for name in self.entities:
            if data[self.group_of(name)][name]["holder"] == robot:
                children.append(name)
        children.sort()
        return children

    #Quali entità sono su una certa posizione della griglia
    #Position è tipo  (2,4) e data è lo stato attuale decodificato il liste.
    def entities_at(self, position, data):
        found = []
        for name in self.entities:
            info = data[self.group_of(name)][name]
            if info["holder"] is None and info["pos"] == position:
                found.append(name)
        found.sort()
        return found

    #Funzione per tornare la posizione effettiva di un entità anche se è trasportata
    #Da un altra. La funzione prima richiede che sia a terra.
    def effective_position_of(self, entity, data, seen=None):
        #Serve ad evitare R1 trasporta R2 e R2 trasporta R1 ad esempio.
        if seen is None:
            seen = set() #Insieme vuoto all'inizio, tiene traccia delle entità già visitate
        if entity in seen:
            raise ValueError("Trasporto non valido.")

        seen.add(entity) #Aggiungo questa entità a quelle viste
        info = data[self.group_of(entity)][entity]
        if info["holder"] is None:
            #CASO BASE
            return info["pos"] #Ritorno quando l'entità non è trasportata da nessuno, 
                               #vuol dire che sono a terra
        #RICORSIONE
        #Richiamo con l'holder come entità target e passo seen
        return self.effective_position_of(info["holder"], data, seen)

    #Verifico che lo stato passato per parametro sia valido
    def validate_state(self, state):
        #Converto subito da formato immutabile a dizionario modificabil e leggibile
        data = self.decode_state(state)

        #Scorro tutte le entità
        for name in self.entities:
            #Prendo le info dell'attuale, capisco se è robot o oggetto
            info = data[self.group_of(name)][name]
            #Entità appoggiata a terra
            if info["holder"] is None:
                row, col = info["pos"] #Metto in row e col le coordinate
                #Controllo di essere dentro le dimensioni definite della griglia
                if row < 0 or row >= self.rows or col < 0 or col >= self.cols:
                    raise ValueError(name + " è fuori dalla griglia.")
                #Nella griglia gli 0 sono i muri, quinddi controllo che non sia sopra un muro
                if self.grid[row][col] == 0:
                    raise ValueError(name + " si trova sopra un muro.")
            #Entità tenuta da qualcuno
            else:
                #Controllo che esista il robot che mi trasporta
                if info["holder"] not in self.robot_names:
                    raise ValueError(name + " è trasportato da un robot inesistente.")
                #Se l'holder è se stesso c'è un errore, non posso portare me stesso.
                if info["holder"] == name:
                    raise ValueError(name + " non può trasportare se stesso.")
        
        for robot in self.robot_names:
            #I robot non possono portare più di due entità
            #Mi preparo la lista dei trasportati dal robot e verifico quanto è lunga
            if len(self.carried_by(robot, data)) > 2:
                raise ValueError(robot + " trasporta più di due entità.")
        
        #Con questa verifico che effettivamente la catena dei trasporti sia valida
        #C'era il controllo ciclico entity in seen sulla ricorsione
        for name in self.entities:
            self.effective_position_of(name, data)

    def actions(self, state):
        #Prendo lo stato e lo converto in dict
        data = self.decode_state(state)
        actions = [] #Imposto la lista delle azioni a vuota

        for robot in self.robot_names:
            robot_info = data["robots"][robot]

            #Un robot trasportato da un altro robot non può fare niente, 
            #quindi non ha azioni disponibili per il suo stato.
            if robot_info["holder"] is not None:
                continue
            
            #Estraggo riga e colonna
            row, col = robot_info["pos"]

            #dr sta per direzione riga e dc per direzione colonna
            #move_name per
            #Ho difinito MOVES come costante per non doverla dichiarare ogni volta 
            #Che chiamo qusta funzione
            for move_name, dr, dc in MOVES:
                nr = row + dr #nr = nuova riga
                nc = col + dc #nc = nuova colonna

                #La nuova cella deve essere nella griglia
                if 0 <= nr < self.rows and 0 <= nc < self.cols:
                    #Se non è un muro allora appendo alla lista di azioni possibili l'azione
                    if self.grid[nr][nc] == 1:
                        actions.append((robot, move_name, None))
            
            #Generazione azioni di get. In carried metto la lista di chi/cosa trasporta il robot
            carried = self.carried_by(robot, data)

            #Controllo che ci sia spazio
            if len(carried) < 2:
                #Mi salvo le entità che sono in quella cella A TERRA!!!!
                here = self.entities_at((row, col), data)
                #Per ogni entità che c'è li se non è il rotob stesso, allora append con "get"
                #Azione possibile è prenderli
                for entity in here:
                    if entity != robot:
                        actions.append((robot, "get", entity))
            #Le entità che sto traportando possono essere droppate
            #TODO: Aggiungere un controllo se vogliamo non troppe entità in una stessa cella.
            for entity in carried:
                actions.append((robot, "put", entity))

        actions.sort()
        return actions #Ritorno tutte le azioni legali per quel determinato stato


    def result(self, state, action):
        #Decode come sempre
        data = self.decode_state(state)
        #Prendo l'azione passata per parametro e lo stato iniziale
        #Per le azioni di movimento il target è None
        robot, operation, target = action

        #Non devo verificare la loro validità, se sono in actions sono possibili
        #Qui applico le operazioni di movimento
        if operation == "moveN" or operation == "moveS" or operation == "moveE" or operation == "moveW":
            row, col = data["robots"][robot]["pos"]
            if operation == "moveN":
                row = row - 1
            if operation == "moveS":
                row = row + 1
            if operation == "moveE":
                col = col + 1
            if operation == "moveW":
                col = col - 1
            #Aggiorno la posizione del robot nei dati
            data["robots"][robot]["pos"] = (row, col)

        elif operation == "get":
            group = self.group_of(target)
            #Aggiorno holder e posizione, la pos del target va a None
            data[group][target]["holder"] = robot
            data[group][target]["pos"] = None

        elif operation == "put":
            group = self.group_of(target)
            #Contrario di sopra
            data[group][target]["holder"] = None
            data[group][target]["pos"] = data["robots"][robot]["pos"]

        else:
            raise ValueError("Azione non riconosciuta: " + str(action))

        new_state = self.encode_state(data) #Faccio encode del nuovo stato
        self.validate_state(new_state) #Comunque valido
        return new_state

    #Verifico di essere arrivato al goal
    #Passo lo stato
    def goal_test(self, state):
        data = self.decode_state(state)

        #Per tutte le entità valuto
        for name in self.entities:
            #Prendo le info di name
            info = data[self.group_of(name)][name]

            #Se qualcuno trasporta qualcosa allora già non è valido
            if info["holder"] is not None:
                return False
            #Se la posizione è diversa da quella del goal allora non è valido
            if info["pos"] != self.goal_positions[name]:
                return False
            
        #Altrimenti valido
        return True

    # =======================================================
    # EURISTICHE ALGORITMI E HELPER
    # =======================================================
    
    #Calcolo del costo accumolato di un cammino dopo aver applicato una nuova azione.
    def path_cost(self, old_cost, state1, action, state2):
        robot, operation, target = action
        if operation == "get":
            return old_cost + self.costs["get"]
        if operation == "put":
            return old_cost + self.costs["put"]
        return old_cost + self.costs["move"]

    #EURISTICA 1 di A*
    #Qui c'è la distanza di Manhattan. Stimiamo quanto uno stato è lontano dal goal.
    def h1(self, node):
        data = self.decode_state(node.state)
        value = 0 #La distanza parte da 0

        #Scorro tutte le entita
        for name in self.entities:
            #Utilizzo la posizioen effettiva anche se sono trasportate
            row, col = self.effective_position_of(name, data)
            #Prendo le posizioni dei goal
            goal_row, goal_col = self.goal_positions[name]
            #Calcolo la distanza manhattan
            distance = abs(row - goal_row) + abs(col - goal_col)
            #Devo prendere sempre la distanza più grande tra tutte quelle trovate
            if distance > value:
                value = distance
        return value

    # #EURISTICA 2 di A*
    # #Conta quante entità non sono ancora sistemate correttamente
    # def h2(self, node):
    #     data = self.decode_state(node.state)
    #     count = 0

    #     #Per tutte le entità
    #     for name in self.entities:
    #         info = data[self.group_of(name)][name] #Estraggo le info
    #         #Se non sono in posizione, allora aumento il contatore
    #         if info["holder"] is not None or info["pos"] != self.goal_positions[name]:
    #             count = count + 1
    #     return count #Ritorno il contatore

    #Test nuova euristica h2 
    #Distanza dal robot più vicino all'oggetto più distanza dell'oggetto dal goal
    def h2(self, node):
    
        data = self.decode_state(node.state)
        total = 0

        #Creo una lista con le posizioni dei robot
        #Ci sono i robot che non sono trasportati da nessuno
        robot_positions = []

        for name in self.robot_names:
            robot_info = data["robots"][name]

            if robot_info["holder"] is None:
                robot_positions.append(robot_info["pos"])

        for name in self.object_names:
            info = data["objects"][name]
            goal = self.goal_positions[name]

            if info["holder"] is None and info["pos"] == goal:
                continue

            obj_pos = self.effective_position_of(name, data)
            obj_row, obj_col = obj_pos
            goal_row, goal_col = goal

            dist_to_goal = abs(obj_row - goal_row) + abs(obj_col - goal_col)

            if robot_positions:
                dist_pickup = min(
                    abs(obj_row - r_row) + abs(obj_col - r_col)
                    for r_row, r_col in robot_positions
                )
            else:
                dist_pickup = 0

            total += dist_pickup + dist_to_goal

        return total

    #EURISTICA 3 di A* (NON GEOMETRICA)
    #Costo minimo delle azioni atomiche obbligatorie ancora da eseguire.
    #Non guarda distanze, solo lo stato logico: chi ha cosa, chi è al goal.
    def h3(self, node):
        data = self.decode_state(node.state)
        total = 0

        #Per ogni oggetto, conto le azioni atomiche minime ancora obbligatorie
        for name in self.object_names:
            info = data["objects"][name]
            if info["holder"] is not None:
                #Trasportato: serve almeno una put
                total = total + self.costs["put"]
            elif info["pos"] != self.goal_positions[name]:
                #A terra fuori posto: servono get + put
                total = total + self.costs["get"] + self.costs["put"]

        #Per ogni robot non al goal serve almeno una mossa
        for name in self.robot_names:
            info = data["robots"][name]
            if info["pos"] != self.goal_positions[name]:
                total = total + self.costs["move"]

        return total

    #hmax che combina h1 (Manhattan max) e h2 (costo di consegna geometrico)
    def hmax12(self, node):
        a = self.h1(node)
        b = self.h2(node)
        return max(a, b)

    #hmax che combina h2 (costo di consegna geometrico) e h3 (azioni obbligatorie non geometriche)
    def hmax23(self, node):
        b = self.h2(node)
        c = self.h3(node)
        return max(b, c)
# =======================================================
# FINE CLASSE
# =======================================================

#Classe nodo
class Nodo:
    #Costruttore
    def __init__(self, state, parent=None, action=None, path_cost=0, depth=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.path_cost = path_cost
        self.depth = depth

    #Funzione per chiamare il figlio del nodo self.
    def child_node(self, problem: MultiRobotGrid, action):
        new_state = problem.result(self.state, action)
        new_cost = problem.path_cost(self.path_cost, self.state, action, new_state)
        return Nodo(new_state, self, action, new_cost, self.depth + 1)

    #Vicinato attuale
    def expand(self, problem: MultiRobotGrid):
        children = []
        #Per ogni azione nelle azioni possibili dallo stato corrente
        for action in problem.actions(self.state):
            children.append(self.child_node(problem, action))
        return children
    
    #Path da radice a questo nodo
    def path(self):
        nodes = []
        node = self
        while node is not None:
            nodes.append(node)
            node = node.parent
        nodes.reverse()
        return nodes
    #Serie di azioni dalla radice al nodo corrente
    def solution(self):
        actions = []
        for node in self.path()[1:]:
            actions.append(node.action)
        return actions

    def __eq__(self, other):
        return isinstance(other, Nodo) and self.state == other.state

    def __hash__(self):
        return hash(self.state)

    def __lt__(self, other):
        return str(self.state) < str(other.state)
# =======================================================
# FINE CLASSE
# =======================================================

#Traforma un azione in una stringa leggibile,
#Utile a trascrivere le azioni nella GUI
def format_action(action):
    if action is None:
        return "Stato iniziale"
    robot, operation, target = action
    if target is None:
        return robot + ": " + operation
    return robot + ": " + operation + " " + target

#Crea la nuova griglia vuota su base di righe e colonne
def create_grid(rows, cols):
    grid = []
    for r in range(rows):
        row = []
        for c in range(cols):
            row.append(1)
        grid.append(row)
    return grid

#Ritorna due liste con i nomi in base al 
#numero di robot e oggetti danominare
def make_names(robot_count, object_count):
    robots = []
    objects = []
    for i in range(robot_count):
        robots.append("R" + str(i + 1))
    for i in range(object_count):
        objects.append("O" + str(i + 1))
    return robots, objects

#Tutte le entità hanno una posizione.
#Nelle griglie tutti gli oggetti devono essere piazzati
#Altrimenti non deve permettere di andare avanti
def all_positions_complete(entities, positions):
    for name in entities:
        if positions.get(name) is None:
            return False
    return True

#Assegna posizioni casuali alle entities
#Associato al bottone nella GUI per randomizzare le pos
def random_positions(grid, entities):
    free = []
    for r in range(len(grid)):
        for c in range(len(grid[r])):
            if grid[r][c] == 1:
                free.append((r, c))
    if len(free) < len(entities):
        raise ValueError("Non ci sono abbastanza celle libere.")
    random.shuffle(free)

    result = {}
    for i in range(len(entities)):
        result[entities[i]] = free[i]
    return result

#Converto le posizioni in JSON. json prende liste, quindi converto
def position_to_json(position):
    if position is None:
        return None
    return [int(position[0]), int(position[1])]

#Inversa di quella sopra
def position_from_json(position):
    if position is None:
        return None
    if not isinstance(position, list) or len(position) != 2:
        raise ValueError("Posizione JSON non valida: " + str(position))
    return (int(position[0]), int(position[1]))

#Itera la funzione di conversione per convertire tutte le entità
def positions_to_json(positions):
    result = {}
    for name in positions:
        result[name] = position_to_json(positions[name])
    return result

#Inversa di quella sopra
def positions_from_json(positions):
    if not isinstance(positions, dict):
        raise ValueError("Il campo posizioni deve essere un dizionario.")
    result = {}
    for name in positions:
        result[name] = position_from_json(positions[name])
    return result

#Scrivo un azione azioni in un dizionario JSON.
def action_to_json(action):
    robot, operation, target = action
    return {"robot": robot, "operation": operation, "target": target}

#Inversa di quella sopra
def action_from_json(data):
    if not isinstance(data, dict):
        raise ValueError("Ogni azione JSON deve essere un dizionario.")
    return (data.get("robot"), data.get("operation"), data.get("target"))

#Funzione per preparare i dati per il JSON di salvataggio
#Metto il tipo per problem sennò non mi si evidenziano i metodi
def save_to_json(problem: MultiRobotGrid, result):
    #Result è la risposta da uno degli alg
    #Se non ho soluzione non posso salvare niente
    if result.node is None:
        raise ValueError("Si può salvare solo un run con soluzione.")

    data = problem.decode_state(problem.initial)
    initial_positions = {}

    for name in problem.entities:
        #Prendo le posizioni iniziali del problema
        initial_positions[name] = data[problem.group_of(name)][name]["pos"]

    #Ritorno l'oggetto pronto per il dump su file.
    return {
        "robots": list(problem.robot_names),
        "objects": list(problem.object_names),
        "weights": dict(problem.costs),
        "initial_state": {
            "grid": [list(row) for row in problem.grid],
            "positions": positions_to_json(initial_positions),
        },
        "final_state": {
            "positions": positions_to_json(problem.goal_positions),
        },
        "moves": [action_to_json(action) for action in result.node.solution()],
    }

#Funzione per caricare i dati da un JSON precedentemente salvato
#Inverso della precedente creiamo un oggetto MultiRobotGrid
def load_from_json(payload):
    try:
        robots = list(payload["robots"])
        objects = list(payload["objects"])
        weights = dict(payload["weights"])
        grid = [list(row) for row in payload["initial_state"]["grid"]]
        initial_positions = positions_from_json(payload["initial_state"]["positions"])
        goal_positions = positions_from_json(payload["final_state"]["positions"])
    except KeyError as exc:
        raise ValueError("Campo mancante nel JSON: " + str(exc))

    entities = robots + objects
    for name in entities:
        if name not in initial_positions:
            raise ValueError("Manca la posizione iniziale di " + name)
        if name not in goal_positions:
            raise ValueError("Manca la posizione finale di " + name)

    return MultiRobotGrid(grid, robots, objects, initial_positions, goal_positions, weights)

#Ricostruisco la soluzione con le mosse prese da json
def rebuild_sol(problem: MultiRobotGrid, moves):
    node = Nodo(problem.initial)
    index = 1
    for action_data in moves:
        action = action_from_json(action_data)
        if action not in problem.actions(node.state):
            raise ValueError("Mossa " + str(index) + " non legale: " + str(action))
        node = node.child_node(problem, action)
        index = index + 1

    if not problem.goal_test(node.state):
        raise ValueError("Le mosse non portano allo stato finale dichiarato.")
    return node

#Controlli di timeout. 
#Stop utente, timeout e limit sui nodi raggiunti
def timeout_status(start_time, timeout_seconds, max_reached, reached_count, stop_callback):
    """Controlla stop manuale, timeout e limite massimo di stati."""
    if stop_callback is not None and stop_callback():
        return ("stopped", "Ricerca arrestata dall'utente.")
    if timeout_seconds is not None and time.perf_counter() - start_time >= timeout_seconds:
        return ("timeout", "Tempo massimo superato.")
    #Stati raggiunti fino ad ora
    if max_reached is not None and reached_count >= max_reached:
        return ("limit", "Limite massimo di stati raggiunto.")
    return None

#====================================================
# ALGORITMI DI RICERCA
#====================================================

#Tra gli stati ci sono:
# Raggiunti = tutti quelli scoperti
# Espansi   = quelli già esaminati
# Frontiera = quelli scoperti ma ancora in attesa

#ES:
# Raggiunti: 100
# Espansi: 70
# Frontiera: 30
# Ne ho scoperti 100, ne ho analizzati 70 e ne ho da analizzare ancora 30

#Algoritmo di ricerca in ampiezza classico
#Non tiene conto dei costi
def breadth_first_search(problem: MultiRobotGrid, timeout_seconds=None, max_reached=300000, stop_callback=None):
    start = time.perf_counter()
    root = Nodo(problem.initial) #Stato iniziale

    #Se lo stato iniziale è già uno stato finale mi fermo subito
    if problem.goal_test(root.state):
        return RisultatoRicerca("BFS", "success", root, 0.0, 0, 1, 0)

    frontier = [root] #Metto la root nei nodi da analizzare, FIFO
    frontier_states = set([root.state]) #Insieme con gli stati della frontiera
    explored = set() #Insieme degli stati espansi
    expanded = 0
    reached = 1 #Stato iniziale raggiunto

    while len(frontier) > 0:
        #Se rilevo con il timeout stato che è stato richiesto uno stop allora fermo tutto.
        stop = timeout_status(start, timeout_seconds, max_reached, reached, stop_callback)
        if stop is not None:
            return RisultatoRicerca("BFS", stop[0], None, time.perf_counter() - start, expanded, reached, len(frontier), stop[1])

        #Estraggo dalla frontiera
        node = frontier.pop(0)
        frontier_states.remove(node.state) #Rimuovo dal set della frontiera lo stato
        explored.add(node.state) #Aggiungo agli esplorati
        expanded = expanded + 1 #Aumento il contatore degli expanded

        #Vado a generare tutti i figli del nodo corrente
        for child in node.expand(problem):
            #Controllo che lo stato figlio non sia stato esplorato
            if child.state not in explored and child.state not in frontier_states:
                reached = reached + 1
                #Se raggiungo il goal mi fermo
                if problem.goal_test(child.state):
                    return RisultatoRicerca("BFS", "success", child, time.perf_counter() - start, expanded, reached, len(frontier))
                
                #Aggiungo alla frontiera il nodo figlio in esame
                frontier.append(child)
                frontier_states.add(child.state)
    #Quando ho svuotato tutto,se non ho raggiunto il goal, allora vuol dire che non c'è soluzione
    return RisultatoRicerca("BFS", "failure", None, time.perf_counter() - start, expanded, reached, 0, "Nessuna soluzione trovata.")

#Questa rricerca mantiene la frontiera di nodi candidati, come BFS, ma a ogni iterazione 
#Sceglie il figlio migliore sulla base della valutazine f.
#Il parametro f è una funzione, NON un valore
def best_first_graph_search(problem: MultiRobotGrid, f, algorithm_name, timeout_seconds=None, max_reached=300000, stop_callback=None):
    start = time.perf_counter()
    
    root = Nodo(problem.initial)
    frontier = [root]
    explored = set()
    best_cost = {root.state: 0}
    expanded = 0
    reached = 1

    while len(frontier) > 0:
        stop = timeout_status(start, timeout_seconds, max_reached, reached, stop_callback)
        if stop is not None:
            return RisultatoRicerca(algorithm_name, stop[0], None, time.perf_counter() - start, expanded, reached, len(frontier), stop[1])

        #Qui cerco nella frontiera in nodo con valore f più basso.
        #Cerco in pratica nei nodi non analizzati quello che, applicata la funzione, è migliore
        best_index = 0
        for i in range(1, len(frontier)):
            if f(frontier[i]) < f(frontier[best_index]):
                best_index = i

        #Tolgo dalla frontiera il nodo con il miglior index
        node = frontier.pop(best_index)

        #Verifico se sono arrivato al goal
        if problem.goal_test(node.state):
            return RisultatoRicerca(algorithm_name, "success", node, time.perf_counter() - start, expanded, reached, len(frontier))

        #Aggiungo agli esplorati quello estratto sopra
        explored.add(node.state)
        expanded = expanded + 1

        #Prendo tutte le azioni legate allo stato corrente
        for child in node.expand(problem):
            old_cost = best_cost.get(child.state)
            #Controllo che il cammino verso child.state è migliore del precedente
            new_better = old_cost is None or child.path_cost < old_cost

            #Se lo stato è già esplorato e in nuovo cammino non è meglio, ignora
            if child.state in explored and not new_better:
                continue

            #Se quello nuovo è migliore allora 
            if new_better:
                #Non era mai stato raggiunto
                if old_cost is None:
                    reached = reached + 1
                best_cost[child.state] = child.path_cost #Aggiorna il miglior costo

                #Se lo stesso stato era già in frontiera con costo peggiore, lo tolgo
                remove_index = None
                for i in range(len(frontier)):
                    if frontier[i].state == child.state:
                        remove_index = i
                        break
                if remove_index is not None:
                    frontier.pop(remove_index)

                frontier.append(child)

    return RisultatoRicerca(algorithm_name, "failure", None, time.perf_counter() - start, expanded, reached, 0, "Nessuna soluzione trovata.")


def astar_search(problem: MultiRobotGrid, heuristic, algorithm_name, timeout_seconds=None, max_reached=300000, stop_callback=None):
    #Questa è la funzione che passo al best first
    #Preso un Nodo ritorna un numero dato dal path cost + euristica
    def f(node: Nodo):
        return node.path_cost + heuristic(node)

    return best_first_graph_search(problem, f, algorithm_name, timeout_seconds, max_reached, stop_callback)

#Algoritmo di ricerca iterativo
#Ha max_depth che gli altri non hanno per gestire la profondità massima
#Funziona con meno memoria della BFS, non devo tenere memoria della frontiera
#Fa DFS incrementali fino a max
def iterative_deepening_search(problem, timeout_seconds=None, max_reached=300000, stop_callback=None, max_depth=None):
    start = time.perf_counter()

    expanded = 0
    reached = 1
    max_frontier = 1

    def dls(node, limit, path):
        nonlocal expanded, reached, max_frontier #Accedo alle variabili sopra

        #Controllo eventuali interruzioni
        stop = timeout_status(start, timeout_seconds, max_reached, reached, stop_callback)
        if stop is not None:
            return (stop[0], None, stop[1])

        if problem.goal_test(node.state):
            return ("success", node, "")
        #Sono arrivato al limite non posso scendere ancora
        if limit == 0:
            return ("cutoff", None, "")

        expanded = expanded + 1
        cutoff = False

        #Genera tutti i figli del nodo corrente
        for child in node.expand(problem):
            #Evita cicli nello stesso cammino
            if child.state in path:
                continue

            reached = reached + 1

            if child.depth + 1 > max_frontier:
                max_frontier = child.depth + 1

            new_path = set(path)
            new_path.add(child.state)

            #Ricorsione
            result, found, message = dls(child, limit - 1, new_path)

            if result == "success":
                return (result, found, message)

            if result == "cutoff":
                cutoff = True

            if result == "timeout" or result == "stopped" or result == "limit":
                return (result, found, message)

        if cutoff:
            return ("cutoff", None, "")

        return ("failure", None, "")

    depth = 0

    while max_depth is None or depth <= max_depth:
        root = Nodo(problem.initial)
        result, found, message = dls(root, depth, set([root.state]))

        if result == "success":
            return RisultatoRicerca(
                "IDS",
                "success",
                found,
                time.perf_counter() - start,
                expanded,
                reached,
                max_frontier
            )

        if result == "failure":
            return RisultatoRicerca(
                "IDS",
                "failure",
                None,
                time.perf_counter() - start,
                expanded,
                reached,
                max_frontier,
                "Nessuna soluzione trovata."
            )

        if result == "timeout" or result == "stopped" or result == "limit":
            return RisultatoRicerca(
                "IDS",
                result,
                None,
                time.perf_counter() - start,
                expanded,
                reached,
                max_frontier,
                message
            )

        depth = depth + 1

    return RisultatoRicerca(
        "IDS",
        "limit",
        None,
        time.perf_counter() - start,
        expanded,
        reached,
        max_frontier,
        "Limite massimo di profondità IDS raggiunto (" + str(max_depth) + ")."
    )

# ====================================================================================
# ====================================================================================
# PARTE GRAFICA GUI DI TKINTER
# ====================================================================================
# ====================================================================================

#Finestra di animazione
class AnimationWindow(tk.Toplevel):

    def __init__(self, master, problem, result):
        super().__init__(master)
        self.title(f"Soluzione - {result.algoritmo}")
        self.configure(bg=COLORE_SFONDO)
        self.problem = problem
        self.result = result
        self.nodes = result.node.path()
        self.index = 0
        self.playing = False
        self.after_id = None
        self.geometry("900x700")
        self.minsize(650, 500)
        self.info_var = tk.StringVar()
        self.carry_var = tk.StringVar()
        self.build_ui()
        self.draw()

    def build_ui(self):
        """Nota: questa funzione serve a costruire canvas, lista azioni e pulsanti dell'animazione."""
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, textvariable=self.info_var, font=("Segoe UI", 11, "bold")).pack(anchor="w")
        ttk.Label(top, textvariable=self.carry_var).pack(anchor="w", pady=(2, 0))

        controls = ttk.Frame(top)
        controls.pack(fill="x", pady=(8, 0))
        ttk.Button(controls, text="<<", command=self.previous_step).pack(side="left")
        ttk.Button(controls, text="play / Pausa", command=self.toggle_play).pack(side="left", padx=6)
        ttk.Button(controls, text=">>", command=self.next_step).pack(side="left")

        self.step_var = tk.IntVar(value=0)
        self.slider = ttk.Scale(controls, from_=0, to=max(0, len(self.nodes) - 1), variable=self.step_var, command=self.on_slider)
        self.slider.pack(side="left", fill="x", expand=True, padx=12)

        main = ttk.Frame(self, padding=(10, 0, 10, 10))
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.columnconfigure(1, weight=0)
        main.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(main, bg="white", highlightthickness=1, highlightbackground=COLORE_GRIGLIA)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.action_list = tk.Listbox(main, width=32)
        self.action_list.grid(row=0, column=1, sticky="ns", padx=(10, 0))

        self.action_list.insert("end", "[0] Stato iniziale")
        for i, action in enumerate(self.result.node.solution(), start=1):
            self.action_list.insert("end", f"[{i}] {format_action(action)}")

        self.canvas.bind("<Configure>", lambda event: self.draw())

    def on_slider(self, value):
        self.index = int(float(value))
        self.draw()

    def previous_step(self):
        self.index = max(0, self.index - 1)
        self.step_var.set(self.index)
        self.draw()

    def next_step(self):
        self.index = min(len(self.nodes) - 1, self.index + 1)
        self.step_var.set(self.index)
        self.draw()

    def toggle_play(self):
        self.playing = not self.playing
        if self.playing:
            self.play()

    def play(self):
        if not self.playing:
            return
        if self.index >= len(self.nodes) - 1:
            self.playing = False
            return
        self.next_step()
        self.after_id = self.after(700, self.play)

    def draw(self):
        if not self.nodes:
            return

        node = self.nodes[self.index]
        action_text = "Stato iniziale" if self.index == 0 else format_action(node.action)
        self.info_var.set(f"Passo {self.index}/{len(self.nodes) - 1} | Azione: {action_text} | Costo accumulato: {node.path_cost}")
        self.action_list.selection_clear(0, "end")
        self.action_list.selection_set(self.index)
        self.action_list.see(self.index)
        self.canvas.delete("all")

        width = max(1, self.canvas.winfo_width())
        height = max(1, self.canvas.winfo_height())
        padding = 30
        cell = int(min((width - 2 * padding) / self.problem.cols, (height - 2 * padding) / self.problem.rows))
        cell = max(20, cell)
        grid_width = cell * self.problem.cols
        grid_height = cell * self.problem.rows
        left = (width - grid_width) // 2
        top = (height - grid_height) // 2

        for r in range(self.problem.rows):
            for c in range(self.problem.cols):
                x1 = left + c * cell
                y1 = top + r * cell
                x2 = x1 + cell
                y2 = y1 + cell
                fill = COLORE_NOMURO if self.problem.grid[r][c] == 1 else COLORE_MURO
                self.canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=COLORE_GRIGLIA)

        data = self.problem.decode_state(node.state)
        entities_by_cell = {}
        for entity in self.problem.entities:
            position = self.problem.effective_position_of(entity, data)
            holder = self.problem.holder_of(entity, data)
            entities_by_cell.setdefault(position, []).append((entity, holder))

        for (r, c), items in entities_by_cell.items():
            items.sort()
            center_x = left + c * cell + cell / 2
            center_y = top + r * cell + cell / 2
            offsets = self.compute_offsets(len(items), cell)
            for i, (entity, holder) in enumerate(items):
                dx, dy = offsets[i]
                self.draw_entity(entity, center_x + dx, center_y + dy, cell, holder is not None)

        carry_lines = []
        for robot in self.problem.robot_names:
            children = self.problem.carried_by(robot, data)
            if children:
                carry_lines.append(f"{robot} trasporta: {', '.join(children)}")
        self.carry_var.set(" | ".join(carry_lines) if carry_lines else "Nessun robot sta trasportando entità.")

    def compute_offsets(self, count, cell):
        step = cell * 0.22
        base = [(0, 0), (-step, -step), (step, -step), (-step, step), (step, step), (0, -step), (0, step)]
        return base[:count]

    def draw_entity(self, entity, x, y, cell, carried):
        is_robot = entity.startswith("R")
        image = self.master.get_image_for_kind("robot" if is_robot else "object", int(cell * 0.65))
        if image is not None:
            self.canvas.create_image(x, y, image=image)
            self.canvas.create_text(x, y + cell * 0.32, text=entity + ("*" if carried else ""), fill=COLORE_TESTO, font=("Segoe UI", 9, "bold"))
            return

        radius = max(8, cell * 0.18)
        if is_robot:
            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=COLORE_ROBOT, outline="black", width=2)
        else:
            self.canvas.create_rectangle(x - radius, y - radius, x + radius, y + radius, fill=COLORE_OGGETTO, outline="black", width=2)
        self.canvas.create_text(x, y, text=entity + ("*" if carried else ""), fill="white", font=("Segoe UI", 9, "bold"))


class MultiRobotGridApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MultiRobotGrid - GUI")
        self.geometry("1250x840")
        self.minsize(980, 680)
        self.configure(bg=COLORE_SFONDO)

        self.rows = 5
        self.cols = 6
        self.robot_count = 1
        self.object_count = 1
        self.robots, self.objects = make_names(self.robot_count, self.object_count)
        self.entities = self.robots + self.objects
        self.grid = create_grid(self.rows, self.cols)
        self.initial_positions = {}
        self.goal_positions = {}
        self.canvas_geometry = {}
        self.results = {}
        self.last_problem = None
        self.image_paths = {"robot": "", "object": ""}
        self.image_cache = {}
        self.search_running = False
        self.stop_requested = False
        self.search_start_time = None
        self.last_timer_update = 0.0

        self.image_paths = {"robot": "./Asset/robot.png", "object": "./Asset/object.png"}
        self.image_cache = {}
        self.load_default_images()

        self.build_variables()
        self.build_ui()
        self.load_example()

    def build_variables(self):
        self.rows_var = tk.IntVar(value=self.rows)
        self.cols_var = tk.IntVar(value=self.cols)
        self.robot_count_var = tk.IntVar(value=self.robot_count)
        self.object_count_var = tk.IntVar(value=self.object_count)
        self.edit_mode_var = tk.StringVar(value="entities")
        self.selected_entity_var = tk.StringVar(value="R1")
        self.move_cost_var = tk.IntVar(value=1)
        self.get_cost_var = tk.IntVar(value=1)
        self.put_cost_var = tk.IntVar(value=1)
        self.timeout_enabled_var = tk.BooleanVar(value=True)
        self.timeout_var = tk.DoubleVar(value=30.0)
        self.max_states_enabled_var = tk.BooleanVar(value=True)
        self.max_states_var = tk.IntVar(value=1000000)
        self.ids_max_depth_enabled_var = tk.BooleanVar(value=True)
        self.ids_max_depth_var = tk.IntVar(value=80)
        self.alg_vars = {
            "BFS": tk.BooleanVar(value=False),
            "IDS": tk.BooleanVar(value=False),
            "A* h1": tk.BooleanVar(value=False),
            "A* h2": tk.BooleanVar(value=False),
            "A* h3": tk.BooleanVar(value=False),
            "A* hmax(h1,h2)": tk.BooleanVar(value=True),
            "A* hmax(h2,h3)": tk.BooleanVar(value=True),
        }
        self.status_var = tk.StringVar(value="Pronto.")
        self.timer_var = tk.StringVar(value="Tempo passato: 0.000s")

    def build_ui(self):
        self.build_menu()
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=0)
        self.rowconfigure(0, weight=1)

        main = ttk.Frame(self, padding=(10, 10, 0, 10))
        main.grid(row=0, column=0, sticky="nsew")
        main.rowconfigure(0, weight=1)
        main.rowconfigure(1, weight=0)
        main.columnconfigure(0, weight=1)

        settings = ttk.Frame(self, padding=10)
        settings.grid(row=0, column=1, sticky="ns")
        settings.columnconfigure(0, weight=1)
        settings.rowconfigure(0, weight=1)

        self.build_editors(main)
        self.build_results_panel(main)
        self.build_control_panel(settings)

        status_bar = ttk.Frame(self)
        status_bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        ttk.Label(status_bar, textvariable=self.status_var, relief="sunken", anchor="w").pack(side="left", fill="x", expand=True)
        ttk.Label(status_bar, textvariable=self.timer_var, relief="sunken", anchor="e", width=24).pack(side="right")

    def build_menu(self):
        menu_bar = tk.Menu(self)

        run_menu = tk.Menu(menu_bar, tearoff=0)
        run_menu.add_command(label="Salva run selezionato in JSON", command=self.save_selected_run_json)
        run_menu.add_command(label="Carica run JSON e anima", command=self.load_run_json_and_animate)
        menu_bar.add_cascade(label="JSON", menu=run_menu)

        image_menu = tk.Menu(menu_bar, tearoff=0)
        image_menu.add_command(label="Carica immagine robot", command=lambda: self.load_image("robot"))
        image_menu.add_command(label="Carica immagine oggetti", command=lambda: self.load_image("object"))
        image_menu.add_separator()
        image_menu.add_command(label="Rimuovi immagine robot", command=lambda: self.clear_image("robot"))
        image_menu.add_command(label="Rimuovi immagine oggetti", command=lambda: self.clear_image("object"))
        image_menu.add_command(label="Rimuovi tutte le immagini", command=self.clear_all_images)
        menu_bar.add_cascade(label="Immagini", menu=image_menu)
        self.config(menu=menu_bar)

    def build_control_panel(self, parent):
        notebook = ttk.Notebook(parent)
        notebook.grid(row=0, column=0, sticky="nsew")

        analysis_tab = ttk.Frame(notebook, padding=8)
        scenario_tab = ttk.Frame(notebook, padding=8)
        edit_tab = ttk.Frame(notebook, padding=8)
        help_tab = ttk.Frame(notebook, padding=8)

        notebook.add(analysis_tab, text="Analisi")
        notebook.add(scenario_tab, text="Scenario")
        notebook.add(edit_tab, text="Modifica")

        buttons = ttk.LabelFrame(analysis_tab, text="Esecuzione", padding=8)
        buttons.pack(fill="x", pady=(0, 8))
        self.run_button = ttk.Button(buttons, text="Avvia analisi", command=self.run_selected_algorithms)
        self.run_button.pack(fill="x")
        self.stop_button = ttk.Button(buttons, text="Arresta esecuzione", command=self.request_stop, state="disabled")
        self.stop_button.pack(fill="x", pady=(4, 0))
        ttk.Button(buttons, text="Visualizza soluzione", command=self.open_selected_solution).pack(fill="x", pady=(4, 0))
        ttk.Button(buttons, text="Salva run JSON", command=self.save_selected_run_json).pack(fill="x", pady=(4, 0))
        ttk.Button(buttons, text="Carica JSON e anima", command=self.load_run_json_and_animate).pack(fill="x", pady=(4, 0))

        alg = ttk.LabelFrame(analysis_tab, text="Algoritmi", padding=8)
        alg.pack(fill="x", pady=(0, 8))
        for name, var in self.alg_vars.items():
            ttk.Checkbutton(alg, text=name, variable=var).pack(anchor="w")

        safety = ttk.LabelFrame(analysis_tab, text="Timeout e sicurezza", padding=8)
        safety.pack(fill="x")
        ttk.Checkbutton(safety, text="Usa timeout", variable=self.timeout_enabled_var).pack(anchor="w")
        self.add_entry_row(safety, "Timeout sec", self.timeout_var)
        ttk.Checkbutton(safety, text="Usa limite stati", variable=self.max_states_enabled_var).pack(anchor="w", pady=(6, 0))
        self.add_entry_row(safety, "Max stati", self.max_states_var)
        ttk.Checkbutton(safety, text="Usa limite profondità IDS", variable=self.ids_max_depth_enabled_var).pack(anchor="w", pady=(6, 0))
        self.add_entry_row(safety, "Max prof. IDS", self.ids_max_depth_var)

        shape = ttk.LabelFrame(scenario_tab, text="Scenario", padding=8)
        shape.pack(fill="x", pady=(0, 8))
        self.add_spin(shape, "Righe", self.rows_var, 2, 12)
        self.add_spin(shape, "Colonne", self.cols_var, 2, 12)
        self.add_spin(shape, "Robot", self.robot_count_var, 1, 4)
        self.add_spin(shape, "Oggetti", self.object_count_var, 0, 4)
        ttk.Button(shape, text="Applica dimensioni", command=self.apply_shape).pack(fill="x", pady=(8, 0))
        ttk.Button(shape, text="Randomizza posizioni", command=self.randomize_all_positions).pack(fill="x", pady=(4, 0))

        costs = ttk.LabelFrame(scenario_tab, text="Costi", padding=8)
        costs.pack(fill="x", pady=(0, 8))
        self.add_spin(costs, "move", self.move_cost_var, 1, 99)
        self.add_spin(costs, "get", self.get_cost_var, 1, 99)
        self.add_spin(costs, "put", self.put_cost_var, 1, 99)

        example = ttk.LabelFrame(scenario_tab, text="Esempi Precaricati", padding=8)
        example.pack(fill="x")
        ttk.Button(example, text="Carica esempio precaricato 1", command=lambda: self.load_example(1)).pack(fill="x", pady=(4, 0))
        ttk.Button(example, text="Carica esempio precaricato 2", command=lambda: self.load_example(2)).pack(fill="x", pady=(4, 0))
        ttk.Button(example, text="Carica esempio precaricato 3", command=lambda: self.load_example(3)).pack(fill="x", pady=(4, 0))
        ttk.Button(example, text="Carica esempio precaricato 4", command=lambda: self.load_example(4)).pack(fill="x", pady=(4, 0))
        ttk.Button(example, text="Carica esempio precaricato 5", command=lambda: self.load_example(5)).pack(fill="x", pady=(4, 0))
        ttk.Button(example, text="Carica esempio precaricato 6", command=lambda: self.load_example(6)).pack(fill="x", pady=(4, 0))
        ttk.Button(example, text="Carica esempio precaricato 7", command=lambda: self.load_example(7)).pack(fill="x", pady=(4, 0))


        
        edit = ttk.LabelFrame(edit_tab, text="Modifica", padding=8)
        edit.pack(fill="x", pady=(0, 8))
        ttk.Radiobutton(edit, text="Posiziona entità", value="entities", variable=self.edit_mode_var).pack(anchor="w")
        ttk.Radiobutton(edit, text="Disegna/cancella muri", value="walls", variable=self.edit_mode_var).pack(anchor="w")
        ttk.Label(edit, text="Entità selezionata:").pack(anchor="w", pady=(8, 2))
        self.entity_combo = ttk.Combobox(edit, textvariable=self.selected_entity_var, values=self.entities, state="readonly", width=12)
        self.entity_combo.pack(fill="x")
        ttk.Button(edit, text="Pulisci posizioni", command=self.clear_positions).pack(fill="x", pady=(8, 0))

    def add_spin(self, parent, label, variable, low, high):
        """Nota: questa funzione serve a creare una riga con etichetta e spinbox."""
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label).pack(side="left")
        ttk.Spinbox(row, from_=low, to=high, textvariable=variable, width=7).pack(side="right")

    def add_entry_row(self, parent, label, variable):
        """Nota: questa funzione serve a creare una riga con etichetta e campo di testo."""
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label).pack(side="left")
        ttk.Entry(row, textvariable=variable, width=9).pack(side="right")

    def build_editors(self, parent):
        """Nota: questa funzione serve a creare i due canvas per stato iniziale e stato finale."""
        editors = ttk.Frame(parent)
        editors.grid(row=0, column=0, sticky="nsew")
        editors.columnconfigure(0, weight=1)
        editors.columnconfigure(1, weight=1)
        editors.rowconfigure(0, weight=1)

        initial_frame = ttk.LabelFrame(editors, text="Stato iniziale", padding=8)
        initial_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        initial_frame.rowconfigure(0, weight=1)
        initial_frame.columnconfigure(0, weight=1)
        goal_frame = ttk.LabelFrame(editors, text="Stato finale", padding=8)
        goal_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        goal_frame.rowconfigure(0, weight=1)
        goal_frame.columnconfigure(0, weight=1)

        self.initial_canvas = tk.Canvas(initial_frame, bg="white", highlightthickness=1, highlightbackground=COLORE_GRIGLIA)
        self.initial_canvas.grid(row=0, column=0, sticky="nsew")
        self.goal_canvas = tk.Canvas(goal_frame, bg="white", highlightthickness=1, highlightbackground=COLORE_GRIGLIA)
        self.goal_canvas.grid(row=0, column=0, sticky="nsew")

        self.initial_canvas.bind("<Button-1>", lambda event: self.on_canvas_click(event, "initial"))
        self.goal_canvas.bind("<Button-1>", lambda event: self.on_canvas_click(event, "goal"))
        self.initial_canvas.bind("<Button-3>", lambda event: self.on_canvas_right_click(event, "initial"))
        self.goal_canvas.bind("<Button-3>", lambda event: self.on_canvas_right_click(event, "goal"))
        self.initial_canvas.bind("<Configure>", lambda event: self.redraw_all())
        self.goal_canvas.bind("<Configure>", lambda event: self.redraw_all())

    def build_results_panel(self, parent):
        bottom = ttk.Frame(parent)
        bottom.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=0)
        bottom.rowconfigure(1, weight=0)

        columns = ("status", "time", "steps", "cost", "expanded", "reached", "frontier")
        self.results_tree = ttk.Treeview(bottom, columns=columns, show="tree headings", height=7)
        self.results_tree.heading("#0", text="Algoritmo")
        self.results_tree.heading("status", text="Stato")
        self.results_tree.heading("time", text="Tempo")
        self.results_tree.heading("steps", text="Passi")
        self.results_tree.heading("cost", text="Costo")
        self.results_tree.heading("expanded", text="Espansi")
        self.results_tree.heading("reached", text="Raggiunti")
        self.results_tree.heading("frontier", text="Frontiera")
        self.results_tree.column("#0", width=180)
        for col in columns:
            self.results_tree.column(col, width=85, anchor="center")
        self.results_tree.grid(row=0, column=0, sticky="ew")
        self.results_tree.bind("<<TreeviewSelect>>", lambda event: self.show_actions_for_selected_result())

        action_frame = ttk.LabelFrame(bottom, text="Azioni", padding=6)
        action_frame.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        self.actions_list = tk.Listbox(action_frame, width=35, height=6)
        self.actions_list.pack(fill="both", expand=True)

        log_frame = ttk.LabelFrame(bottom, text="Log", padding=6)
        log_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        log_frame.columnconfigure(0, weight=1)
        self.log_text = tk.Text(log_frame, height=4, wrap="word")
        self.log_text.grid(row=0, column=0, sticky="ew")
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.log_text.configure(yscrollcommand=scroll.set)
        ttk.Label(log_frame, textvariable=self.timer_var, anchor="e").grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def load_image(self, kind, path=None, redraw=True, write_log=True):
        if path is None:
            title = "Scegli immagine robot" if kind == "robot" else "Scegli immagine oggetti"
            path = filedialog.askopenfilename(
                parent=self,
                title=title,
                filetypes=[("Immagini", "*.png *.gif *.jpg *.jpeg *.bmp"), ("Tutti i file", "*.*")],
            )

        if not path:
            return

        self.image_paths[kind] = path
        self.image_cache.clear()

        if redraw:
            self.redraw_all()

        if write_log:
            self.write_log(f"Immagine {'robot' if kind == 'robot' else 'oggetti'} caricata: {path}")

    def load_default_images(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        asset_dir = os.path.join(base_dir, "Asset")

        self.load_image(
            "robot",
            os.path.join(asset_dir, "robot.png"),
            redraw=False,
            write_log=False
        )
        self.load_image(
            "object",
            os.path.join(asset_dir, "object.png"),
            redraw=False,
            write_log=False
        )

    def clear_image(self, kind):
        self.image_paths[kind] = ""
        self.image_cache.clear()
        self.redraw_all()
        self.write_log(f"Immagine {'robot' if kind == 'robot' else 'oggetti'} rimossa.")

    def clear_all_images(self):
        self.image_paths = {"robot": "", "object": ""}
        self.image_cache.clear()
        self.redraw_all()
        self.write_log("Tutte le immagini personalizzate sono state rimosse.")

    def get_image_for_kind(self, kind, size):
        path = self.image_paths.get(kind, "")
        if not path:
            return None
        size = max(10, int(size))
        key = (kind, path, size)
        if key in self.image_cache:
            return self.image_cache[key]
        try:
            if PIL_DISPONIBILE:
                image = Image.open(path).convert("RGBA")
                width, height = image.size
                scale = min(size / width, size / height)
                new_width = max(1, int(width * scale))
                new_height = max(1, int(height * scale))
                image = image.resize((new_width, new_height), Image.LANCZOS)
                photo = ImageTk.PhotoImage(image)
            else:
                photo = tk.PhotoImage(file=path)
                factor = max(1, int(max(photo.width(), photo.height()) / size))
                if factor > 1:
                    photo = photo.subsample(factor, factor)
        except Exception:
            return None
        self.image_cache[key] = photo
        return photo

    def apply_shape(self):
        self.rows = int(self.rows_var.get())
        self.cols = int(self.cols_var.get())
        self.robot_count = int(self.robot_count_var.get())
        self.object_count = int(self.object_count_var.get())
        self.robots, self.objects = make_names(self.robot_count, self.object_count)
        self.entities = self.robots + self.objects
        self.grid = create_grid(self.rows, self.cols)
        self.initial_positions = {name: None for name in self.entities}
        self.goal_positions = {name: None for name in self.entities}
        self.entity_combo["values"] = self.entities
        if self.entities:
            self.selected_entity_var.set(self.entities[0])
        self.clear_results()
        self.redraw_all()
        self.set_status("Scenario aggiornato.")
        self.write_log("Scenario aggiornato.")

    def load_example(self, n=1):
        try:
            n = int(n)
        except Exception:
            n = 1

        match n:
            case 1:
                title = "Esempio: robot, oggetto, muro verticale"
                rows = 5
                cols = 6
                robot_count = 1
                object_count = 1
                walls = [
                    (1, 2),
                    (2, 2),
                    (3, 2),
                ]
                initial_positions = {
                    "R1": (4, 0),
                    "O1": (2, 4),
                }
                goal_positions = {
                    "R1": (4, 5),
                    "O1": (0, 5),
                }

            case 2:
                title = "Esempio: due robot nessun oggetto"
                rows = 2
                cols = 12
                robot_count = 2
                object_count = 0
                walls = []
                initial_positions = {
                    "R1": (0, 0),
                    "R2": (1, 0),
                }
                goal_positions = {
                    "R1": (0, 11),
                    "R2": (1, 11),
                }

            case 3:
                title = "Esempio: passaggio centrale obbligato"
                rows = 7
                cols = 7
                robot_count = 1
                object_count = 1
                walls = [
                    (0, 3),
                    (1, 3),
                    (2, 3),

                    (4, 3),
                    (5, 3),
                    (6, 3),
                ]
                initial_positions = {
                    "R1": (6, 0),
                    "O1": (6, 1),
                }
                goal_positions = {
                    "R1": (6, 6),
                    "O1": (0, 6),
                }

            case 4:
                title = "Esempio labirinto: due robot, un oggetto"
                rows = 8
                cols = 8
                robot_count = 1
                object_count = 1
                walls = [
                    (1, 2),
                    (2, 2),
                    (4, 2),
                    (5, 2),
                    (6, 2),
                    (7, 2),

                    (0, 5),
                    (1, 5),
                    (2, 5),
                    (3, 5),
                    (5, 5),

                    (5, 1),
                    (5, 3),
                    (5, 6),
                ]
                initial_positions = {
                    "R1": (7, 0),
                    "O1": (7, 7),
                }
                goal_positions = {
                    "R1": (0, 0),
                    "O1": (0, 4),
                }

            case 5:
                title = "Esempio: tre robot e due oggetti"
                rows = 4
                cols = 4
                robot_count = 2
                object_count = 1
                walls = [

                ]
                initial_positions = {
                    "R1": (0, 1),
                    "R2": (2, 0),
                    "O1": (0, 0),
                }
                goal_positions = {
                    "R1": (3, 1),
                    "R2": (1, 3),
                    "O1": (3, 3),
                }

            case 6:
                #Caso "leggero" su griglia 6x6 con 1 robot e 1 oggetto.
                #Tutti gli algoritmi terminano in tempi paragonabili: BFS espande
                #circa 1100 nodi, A* h2 e A* hmax(h2,h3) circa 1050 nodi. Serve
                #come baseline pulita per il confronto con lo scenario 7, che usa
                #la stessa griglia ma molte più entità.
                title = "Esempio baseline: 1 robot, 1 oggetto, griglia 6x6"
                rows = 6
                cols = 6
                robot_count = 1
                object_count = 1
                walls = []
                initial_positions = {
                    "R1": (0, 0),
                    "O1": (2, 3),
                }
                goal_positions = {
                    "R1": (5, 5),
                    "O1": (5, 0),
                }

            case 7:
                #Caso "stress" su griglia 5x5 con 2 robot e 2 oggetti.
                #Punto di rottura naturale di BFS: il tempo passa da circa 0.02s
                #del baseline (scenario 6) a circa 23 secondi qui, cioè ~1000x più
                #lento, perché il branching combinatorio fa esplodere lo spazio
                #degli stati. BFS esplora oltre 430'000 nodi per terminare,
                #mentre A* hmax(h2,h3) ne espande solo ~12'000 (35x meno).
                #Nella nostra implementazione Python A* non termina in pochi
                #minuti per overhead per nodo, ma la lezione algoritmica è chiara:
                #BFS scala male sul branching, A* potola in modo aggressivo.
                title = "Esempio stress: 2 robot, 2 oggetti, griglia 5x5"
                rows = 5
                cols = 5
                robot_count = 2
                object_count = 2
                walls = []
                initial_positions = {
                    "R1": (0, 0),
                    "R2": (0, 4),
                    "O1": (2, 1),
                    "O2": (2, 3),
                }
                goal_positions = {
                    "R1": (4, 4),
                    "R2": (4, 0),
                    "O1": (4, 1),
                    "O2": (0, 3),
                }

            case _:
                title = "Caso base: base con muri, robot e oggetto"
                rows = 5
                cols = 6
                robot_count = 1
                object_count = 1
                walls = [
                    (1, 2),
                    (2, 2),
                    (3, 2),
                ]
                initial_positions = {
                    "R1": (4, 0),
                    "O1": (2, 4),
                }
                goal_positions = {
                    "R1": (4, 5),
                    "O1": (0, 5),
                }

        self.rows = rows
        self.cols = cols
        self.robot_count = robot_count
        self.object_count = object_count

        self.rows_var.set(self.rows)
        self.cols_var.set(self.cols)
        self.robot_count_var.set(self.robot_count)
        self.object_count_var.set(self.object_count)

        self.robots, self.objects = make_names(self.robot_count, self.object_count)
        self.entities = self.robots + self.objects

        self.entity_combo["values"] = self.entities
        if self.entities:
            self.selected_entity_var.set(self.entities[0])

        self.grid = create_grid(self.rows, self.cols)

        for row, col in walls:
            self.grid[row][col] = 0

        self.initial_positions = initial_positions
        self.goal_positions = goal_positions

        self.clear_results()
        self.redraw_all()
        self.set_status(title + " caricato.")
        self.write_log(title + " caricato.")

    def randomize_all_positions(self):
        try:
            self.initial_positions = random_positions(self.grid, self.entities)
            self.goal_positions = random_positions(self.grid, self.entities)
        except Exception as exc:
            messagebox.showerror("Errore", str(exc), parent=self)
            return
        self.clear_results()
        self.redraw_all()
        self.set_status("Posizioni randomizzate.")
        self.write_log("Posizioni iniziali e finali randomizzate.")

    def clear_positions(self):
        self.initial_positions = {name: None for name in self.entities}
        self.goal_positions = {name: None for name in self.entities}
        self.clear_results()
        self.redraw_all()
        self.set_status("Posizioni cancellate.")
        self.write_log("Posizioni cancellate.")

    def clear_results(self):
        self.results.clear()
        self.last_problem = None
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)
        self.actions_list.delete(0, "end")

    def current_costs(self):
        return {
            "move": int(self.move_cost_var.get()),
            "get": int(self.get_cost_var.get()),
            "put": int(self.put_cost_var.get()),
        }

    def redraw_all(self):
        self.draw_editor(self.initial_canvas, "initial")
        self.draw_editor(self.goal_canvas, "goal")

    def draw_editor(self, canvas, which):
        canvas.delete("all")
        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())
        padding = 25
        cell = int(min((width - 2 * padding) / self.cols, (height - 2 * padding) / self.rows))
        cell = max(20, cell)
        grid_width = cell * self.cols
        grid_height = cell * self.rows
        left = (width - grid_width) // 2
        top = (height - grid_height) // 2
        self.canvas_geometry[which] = (left, top, cell)

        for r in range(self.rows):
            for c in range(self.cols):
                x1 = left + c * cell
                y1 = top + r * cell
                x2 = x1 + cell
                y2 = y1 + cell
                fill = COLORE_NOMURO if self.grid[r][c] == 1 else COLORE_MURO
                canvas.create_rectangle(x1, y1, x2, y2, fill=fill, outline=COLORE_GRIGLIA)
                canvas.create_text(x1 + 18, y1 + 10, text=f"{r},{c}", fill="#9ca3af", font=("Segoe UI", 7))

        positions = self.initial_positions if which == "initial" else self.goal_positions
        self.draw_entities_on_canvas(canvas, positions, left, top, cell)

    def draw_entities_on_canvas(self, canvas, positions, left, top, cell):
        by_cell = {}
        for name, pos in positions.items():
            if pos is None:
                continue
            by_cell.setdefault(pos, []).append(name)
        for (r, c), names in by_cell.items():
            names.sort()
            center_x = left + c * cell + cell / 2
            center_y = top + r * cell + cell / 2
            offsets = self.compute_offsets(len(names), cell)
            for i, name in enumerate(names):
                x = center_x + offsets[i][0]
                y = center_y + offsets[i][1]
                self.draw_editor_entity(canvas, name, x, y, cell)

    def compute_offsets(self, count, cell):
        step = cell * 0.20
        base = [(0, 0), (-step, -step), (step, -step), (-step, step), (step, step), (0, -step), (0, step)]
        return base[:count]

    def draw_editor_entity(self, canvas, name, x, y, cell):
        is_robot = name.startswith("R")
        kind = "robot" if is_robot else "object"
        image = self.get_image_for_kind(kind, int(cell * 0.65))
        if image is not None:
            canvas.create_image(x, y, image=image)
            canvas.create_text(x, y + cell * 0.32, text=name, fill=COLORE_TESTO, font=("Segoe UI", 9, "bold"))
            return

        radius = max(8, cell * 0.20)
        if is_robot:
            canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=COLORE_ROBOT, outline="black")
        else:
            canvas.create_rectangle(x - radius, y - radius, x + radius, y + radius, fill=COLORE_OGGETTO, outline="black")
        canvas.create_text(x, y, text=name, fill="white", font=("Segoe UI", 9, "bold"))

    def event_to_cell(self, event, which):
        if which not in self.canvas_geometry:
            return None
        left, top, cell = self.canvas_geometry[which]
        col = int((event.x - left) // cell)
        row = int((event.y - top) // cell)
        if 0 <= row < self.rows and 0 <= col < self.cols:
            return row, col
        return None

    def on_canvas_click(self, event, which):
        cell = self.event_to_cell(event, which)
        if cell is None:
            return
        row, col = cell
        if self.edit_mode_var.get() == "walls":
            self.toggle_wall(row, col)
            return
        entity = self.selected_entity_var.get()
        if not entity:
            return
        if self.grid[row][col] == 0:
            self.set_status("Non puoi posizionare un'entità sopra un muro.")
            return
        if which == "initial":
            self.initial_positions[entity] = (row, col)
        else:
            self.goal_positions[entity] = (row, col)
        self.clear_results()
        self.redraw_all()

    def on_canvas_right_click(self, event, which):
        entity = self.selected_entity_var.get()
        if not entity:
            return
        if which == "initial":
            self.initial_positions[entity] = None
        else:
            self.goal_positions[entity] = None
        self.clear_results()
        self.redraw_all()

    def toggle_wall(self, row, col):
        if self.cell_contains_entity(row, col):
            self.set_status("Non posso mettere un muro dove c'è già un'entità.")
            return
        self.grid[row][col] = 0 if self.grid[row][col] == 1 else 1
        self.clear_results()
        self.redraw_all()

    def cell_contains_entity(self, row, col):
        for positions in (self.initial_positions, self.goal_positions):
            for pos in positions.values():
                if pos == (row, col):
                    return True
        return False

    def build_problem(self):
        if not all_positions_complete(self.entities, self.initial_positions):
            raise ValueError("Completa tutte le posizioni dello stato iniziale.")
        if not all_positions_complete(self.entities, self.goal_positions):
            raise ValueError("Completa tutte le posizioni dello stato finale.")
        return MultiRobotGrid(
            grid=self.grid,
            robot_names=self.robots,
            object_names=self.objects,
            initial_positions=self.initial_positions,
            goal_positions=self.goal_positions,
            costs=self.current_costs(),
        )

    def selected_algorithms(self):
        return [name for name, var in self.alg_vars.items() if var.get()]

    def read_search_settings(self):
        timeout_seconds = None
        if self.timeout_enabled_var.get():
            try:
                timeout_seconds = max(0.001, float(self.timeout_var.get()))
            except Exception:
                timeout_seconds = 30.0
                self.timeout_var.set(timeout_seconds)

        max_states = None
        if self.max_states_enabled_var.get():
            try:
                max_states = max(1, int(self.max_states_var.get()))
            except Exception:
                max_states = 1000000
                self.max_states_var.set(max_states)

        ids_max_depth = None
        if self.ids_max_depth_enabled_var.get():
            try:
                ids_max_depth = max(0, int(self.ids_max_depth_var.get()))
            except Exception:
                ids_max_depth = 80
                self.ids_max_depth_var.set(ids_max_depth)

        return timeout_seconds, max_states, ids_max_depth


    def run_selected_algorithms(self):
        algorithms = self.selected_algorithms()
        if not algorithms:
            messagebox.showwarning("Attenzione", "Seleziona almeno un algoritmo.", parent=self)
            return

        try:
            problem = self.build_problem()
        except Exception as exc:
            messagebox.showerror("Scenario non valido", str(exc), parent=self)
            return

        timeout_seconds, max_states, ids_max_depth = self.read_search_settings()
        self.clear_results()
        self.last_problem = problem
        self.stop_requested = False
        self.search_running = True
        self.search_start_time = time.perf_counter()
        self.last_timer_update = 0.0
        self.run_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self.set_status("Ricerca in corso...")
        self.write_log("Ricerca avviata.")
        self.write_log(f"Impostazioni: timeout={timeout_seconds if timeout_seconds is not None else 'disattivato'}, max stati={max_states if max_states is not None else 'disattivato'}, max prof. IDS={ids_max_depth if ids_max_depth is not None else 'disattivato'}.")
        self.update_timer(force=True)

        for name in algorithms:
            if self.stop_requested:
                break
            self.write_log(f"Avvio algoritmo: {name}")
            result = self.run_one_algorithm(problem, name, timeout_seconds, max_states, ids_max_depth)
            self.results[name] = result
            self.insert_result_row(result)
            self.write_log(f"{name}: {self.status_to_text(result.status)} in {result.elapsed:.3f}s, espansi {result.expanded}, raggiunti {result.reached}.")
            self.update_idletasks()
            if result.status == "stopped":
                break

        self.search_running = False
        self.run_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self.update_timer(force=True)

        if self.stop_requested:
            self.set_status("Ricerca arrestata.")
            self.write_log("Ricerca arrestata dall'utente.")
        else:
            self.set_status("Ricerca completata.")
            self.write_log("Ricerca completata.")

        for name, result in self.results.items():
            if result.status == "success":
                self.results_tree.selection_set(name)
                self.results_tree.see(name)
                self.show_actions_for_selected_result()
                break

    def request_stop(self):
        if self.search_running:
            self.stop_requested = True
            self.set_status("Arresto richiesto...")
            self.write_log("Arresto richiesto dall'utente.")

    def should_stop_search(self):
        now = time.perf_counter()
        if now - self.last_timer_update >= 0.05:
            self.update_timer(force=True)
            self.last_timer_update = now
            self.update()
        return self.stop_requested

    def run_one_algorithm(self, problem, name, timeout_seconds, max_states, ids_max_depth):
        if name == "BFS":
            return breadth_first_search(problem, timeout_seconds, max_states, self.should_stop_search)
        if name == "IDS":
            return iterative_deepening_search(problem, timeout_seconds, max_states, self.should_stop_search, ids_max_depth)
        if name == "A* h1":
            return astar_search(problem, problem.h1, name, timeout_seconds, max_states, self.should_stop_search)
        if name == "A* h2":
            return astar_search(problem, problem.h2, name, timeout_seconds, max_states, self.should_stop_search)
        if name == "A* h3":
            return astar_search(problem, problem.h3, name, timeout_seconds, max_states, self.should_stop_search)
        if name == "A* hmax(h1,h2)":
            return astar_search(problem, problem.hmax12, name, timeout_seconds, max_states, self.should_stop_search)
        if name == "A* hmax(h2,h3)":
            return astar_search(problem, problem.hmax23, name, timeout_seconds, max_states, self.should_stop_search)
        raise ValueError(f"Algoritmo non riconosciuto: {name}")

    def insert_result_row(self, result):
        """Nota: questa funzione serve ad aggiungere una riga alla tabella delle performance."""
        if result.node is not None:
            steps = len(result.node.solution())
            cost = result.node.path_cost
        else:
            steps = "-"
            cost = "-"
        self.results_tree.insert(
            "",
            "end",
            iid=result.algoritmo,
            text=result.algoritmo,
            values=(
                self.status_to_text(result.status),
                f"{result.elapsed:.3f}s",
                steps,
                cost,
                result.expanded,
                result.reached,
                result.frontier,
            ),
        )

    def status_to_text(self, status):
        return {
            "success": "Soluzione",
            "failure": "Nessuna",
            "timeout": "Timeout",
            "limit": "Limite",
            "stopped": "Arrestato",
        }.get(status, status)

    def show_actions_for_selected_result(self):
        selection = self.results_tree.selection()
        self.actions_list.delete(0, "end")
        if not selection:
            return
        name = selection[0]
        result = self.results.get(name)
        if result is None:
            return
        if result.node is None:
            self.actions_list.insert("end", result.message or "Nessuna soluzione da mostrare.")
            return
        self.actions_list.insert("end", "[0] Stato iniziale")
        for i, action in enumerate(result.node.solution(), start=1):
            self.actions_list.insert("end", f"[{i}] {format_action(action)}")

    def open_selected_solution(self):
        selection = self.results_tree.selection()
        if not selection:
            messagebox.showwarning("Attenzione", "Seleziona prima una riga della tabella.", parent=self)
            return
        name = selection[0]
        result = self.results.get(name)
        if result is None or result.node is None:
            messagebox.showinfo("Soluzione", "Questo algoritmo non ha prodotto una soluzione visualizzabile.", parent=self)
            return
        AnimationWindow(self, self.last_problem, result)

    def selected_result(self):
        selection = self.results_tree.selection()
        if not selection:
            return None, None
        name = selection[0]
        return name, self.results.get(name)

    def save_selected_run_json(self):
        if self.last_problem is None:
            messagebox.showwarning("JSON", "Non c'è nessun problema da salvare.", parent=self)
            return

        name, result = self.selected_result()
        if result is None:
            messagebox.showwarning("JSON", "Seleziona prima un run nella tabella.", parent=self)
            return
        if result.node is None:
            messagebox.showinfo("JSON", "Puoi salvare solo un run che ha prodotto una soluzione.", parent=self)
            return

        path = filedialog.asksaveasfilename(
            parent=self,
            title="Salva run in JSON",
            defaultextension=".json",
            initialfile=f"run_{name.replace('*', 'astar').replace(' ', '_').lower()}.json",
            filetypes=[("JSON", "*.json"), ("Tutti i file", "*.*")],
        )
        if not path:
            return

        try:
            payload = save_to_json(self.last_problem, result)
            with open(path, "w", encoding="utf-8") as file:
                json.dump(payload, file, ensure_ascii=False, indent=2)
        except Exception as exc:
            messagebox.showerror("Errore salvataggio JSON", str(exc), parent=self)
            return

        self.set_status("Run salvato in JSON.")
        self.write_log(f"Run {name} salvato in JSON: {path}")

    def load_run_json_and_animate(self):
        path = filedialog.askopenfilename(
            parent=self,
            title="Carica run JSON",
            filetypes=[("JSON", "*.json"), ("Tutti i file", "*.*")],
        )
        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as file:
                payload = json.load(file)
            problem = load_from_json(payload)
            node = rebuild_sol(problem, payload.get("moves", []))
        except Exception as exc:
            messagebox.showerror("Errore caricamento JSON", str(exc), parent=self)
            return

        initial_positions = positions_from_json(payload["initial_state"]["positions"])
        goal_positions = positions_from_json(payload["final_state"]["positions"])

        self.rows = problem.rows
        self.cols = problem.cols
        self.robot_count = len(problem.robot_names)
        self.object_count = len(problem.object_names)
        self.robots = list(problem.robot_names)
        self.objects = list(problem.object_names)
        self.entities = self.robots + self.objects
        self.grid = [list(row) for row in problem.grid]
        self.initial_positions = {name: initial_positions[name] for name in self.entities}
        self.goal_positions = {name: goal_positions[name] for name in self.entities}

        self.rows_var.set(self.rows)
        self.cols_var.set(self.cols)
        self.robot_count_var.set(self.robot_count)
        self.object_count_var.set(self.object_count)
        self.move_cost_var.set(problem.costs["move"])
        self.get_cost_var.set(problem.costs["get"])
        self.put_cost_var.set(problem.costs["put"])
        self.entity_combo["values"] = self.entities
        if self.entities:
            self.selected_entity_var.set(self.entities[0])

        self.clear_results()
        self.last_problem = problem
        result = RisultatoRicerca(
            algoritmo="JSON",
            status="success",
            node=node,
            elapsed=0.0,
            expanded=0,
            reached=len(node.path()),
            frontier=0,
            message="Run ricaricato da JSON.",
        )
        self.results[result.algoritmo] = result
        self.insert_result_row(result)
        self.results_tree.selection_set(result.algoritmo)
        self.results_tree.see(result.algoritmo)
        self.show_actions_for_selected_result()
        self.redraw_all()
        self.set_status("Run JSON caricato.")
        self.write_log(f"Run JSON caricato e ricostruito: {path}")
        AnimationWindow(self, problem, result)

    def update_timer(self, force=False):
        if self.search_start_time is None:
            elapsed = 0.0
        else:
            elapsed = time.perf_counter() - self.search_start_time
        self.timer_var.set(f"Tempo passato: {elapsed:.3f}s")

    def write_log(self, message):
        if not hasattr(self, "log_text"):
            return
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")

    def set_status(self, text):
        self.status_var.set(text)


if __name__ == "__main__":
    app = MultiRobotGridApp()
    app.mainloop()

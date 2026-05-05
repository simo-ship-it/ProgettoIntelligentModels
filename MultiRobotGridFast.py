"""
MultiRobotGridFast: versione ottimizzata di MultiRobotGrid usata SOLO per
benchmark di confronto.

Modifiche rispetto alla versione didattica originale:

1. Niente `decode_state` nei percorsi critici: si lavora direttamente sulla
   tupla dello stato.
2. Niente `validate_state` in `result`: si fida della generazione.
3. Niente generator expressions in `min()`: ciclo `for` esplicito.
4. `effective_position_of` non viene chiamata quando l'entità è a terra
   (caso comune): si legge la posizione direttamente dal tuple.
5. Le posizioni goal sono pre-calcolate come tuple indicizzate per posizione,
   evitando lookup nel dizionario `goal_positions`.
6. Mappe nome -> indice pre-calcolate per evitare ricerche lineari.
7. Niente sort di `actions` (irrilevante per la correttezza di BFS/A*).

Le euristiche restano semanticamente identiche: stessi valori per stati
identici, quindi stesso numero di nodi espansi a parità di tie-breaking.

Uso: `from MultiRobotGridFast import MultiRobotGridFast, breadth_first_search,
astar_search` (interfaccia compatibile con la versione originale).
"""

import heapq
import time
from collections import deque


class RisultatoRicerca:
    """Stesso schema della versione originale."""
    def __init__(self, algoritmo, status, node, elapsed, expanded, reached, frontier, message=""):
        self.algoritmo = algoritmo
        self.status = status
        self.node = node
        self.elapsed = elapsed
        self.expanded = expanded
        self.reached = reached
        self.frontier = frontier
        self.message = message


class MultiRobotGridFast:
    """
    Versione ottimizzata. Stato compatibile con la versione originale:

        state = (
            ((nome_robot, holder, riga, colonna), ...),
            ((nome_oggetto, holder, riga, colonna), ...)
        )

    Se un'entità è trasportata, la sua posizione registrata è (-1, -1) e
    `holder` è il nome del robot che la trasporta. Altrimenti `holder` è "".
    """

    def __init__(self, grid, robot_names, object_names, initial_positions, goal_positions, costs=None):
        self.grid = [list(row) for row in grid]
        self.rows = len(self.grid)
        self.cols = len(self.grid[0]) if self.rows > 0 else 0
        self.robot_names = list(robot_names)
        self.object_names = list(object_names)
        self.entities = self.robot_names + self.object_names

        # Mappe nome -> indice per evitare ricerche lineari
        self.robot_idx = {name: i for i, name in enumerate(self.robot_names)}
        self.object_idx = {name: i for i, name in enumerate(self.object_names)}
        self.num_robots = len(self.robot_names)
        self.num_objects = len(self.object_names)

        # Goal positions in formato dict (per compatibilità) e tuple (per velocità)
        self.goal_positions = {name: tuple(goal_positions[name]) for name in self.entities}
        self.goal_robots = tuple(tuple(goal_positions[name]) for name in self.robot_names)
        self.goal_objects = tuple(tuple(goal_positions[name]) for name in self.object_names)

        if costs is None:
            costs = {}
        self.costs = {
            "move": int(costs.get("move", 1)),
            "get": int(costs.get("get", 1)),
            "put": int(costs.get("put", 1)),
        }
        # Costi pre-letti come variabili locali nei percorsi caldi
        self._cost_move = self.costs["move"]
        self._cost_get = self.costs["get"]
        self._cost_put = self.costs["put"]

        # Stato iniziale costruito direttamente come tuple
        robots = tuple(
            (name, "", initial_positions[name][0], initial_positions[name][1])
            for name in self.robot_names
        )
        objects = tuple(
            (name, "", initial_positions[name][0], initial_positions[name][1])
            for name in self.object_names
        )
        self.initial = (robots, objects)

    # ---- helpers ----

    def _effective_pos(self, state, holder, fallback_row, fallback_col):
        """
        Posizione effettiva di un'entità: se non è trasportata, la posizione
        è già nel suo tuple (fallback_row, fallback_col). Se è trasportata,
        risale al robot che la trasporta.
        """
        if not holder:
            return fallback_row, fallback_col
        # È trasportata da un robot. Cerco il robot.
        # I robot non vengono mai trasportati nel nostro problema in pratica,
        # ma supportiamo comunque la chain a 1 livello.
        robots_t = state[0]
        idx = self.robot_idx.get(holder)
        if idx is None:
            return fallback_row, fallback_col
        r = robots_t[idx]
        if not r[1]:
            return r[2], r[3]
        # Catena ricorsiva (raro)
        return self._effective_pos(state, r[1], r[2], r[3])

    # ---- API del problema ----

    def actions(self, state):
        robots_t, objects_t = state
        result = []

        # Conta cosa trasporta ogni robot per il limite di capienza
        carried_count = [0] * self.num_robots
        for r in robots_t:
            h = r[1]
            if h:
                idx = self.robot_idx.get(h)
                if idx is not None:
                    carried_count[idx] += 1
        for o in objects_t:
            h = o[1]
            if h:
                idx = self.robot_idx.get(h)
                if idx is not None:
                    carried_count[idx] += 1

        rows = self.rows
        cols = self.cols
        grid = self.grid

        for i, r in enumerate(robots_t):
            name = r[0]
            holder = r[1]
            if holder:
                continue  # robot trasportato non agisce
            row = r[2]
            col = r[3]

            # Mosse cardinali: cella libera e dentro la griglia
            if row > 0 and grid[row - 1][col] == 1:
                result.append((name, "moveN", None))
            if row < rows - 1 and grid[row + 1][col] == 1:
                result.append((name, "moveS", None))
            if col < cols - 1 and grid[row][col + 1] == 1:
                result.append((name, "moveE", None))
            if col > 0 and grid[row][col - 1] == 1:
                result.append((name, "moveW", None))

            # Get: solo se il robot non è già pieno
            if carried_count[i] < 2:
                for r2 in robots_t:
                    if r2[0] != name and not r2[1] and r2[2] == row and r2[3] == col:
                        result.append((name, "get", r2[0]))
                for o2 in objects_t:
                    if not o2[1] and o2[2] == row and o2[3] == col:
                        result.append((name, "get", o2[0]))

            # Put: per ogni entità che il robot sta trasportando
            for r2 in robots_t:
                if r2[1] == name:
                    result.append((name, "put", r2[0]))
            for o2 in objects_t:
                if o2[1] == name:
                    result.append((name, "put", o2[0]))

        return result

    def result(self, state, action):
        """Applica un'azione senza ricostruire dizionari né validare."""
        robots_t, objects_t = state
        robot_name, op, target = action

        if op == "moveN" or op == "moveS" or op == "moveE" or op == "moveW":
            idx = self.robot_idx[robot_name]
            r = robots_t[idx]
            row, col = r[2], r[3]
            if op == "moveN":
                row -= 1
            elif op == "moveS":
                row += 1
            elif op == "moveE":
                col += 1
            else:  # moveW
                col -= 1
            new_robot = (r[0], r[1], row, col)
            new_robots = robots_t[:idx] + (new_robot,) + robots_t[idx + 1:]
            return (new_robots, objects_t)

        if op == "get":
            if target in self.robot_idx:
                idx = self.robot_idx[target]
                t = robots_t[idx]
                new_t = (t[0], robot_name, -1, -1)
                new_robots = robots_t[:idx] + (new_t,) + robots_t[idx + 1:]
                return (new_robots, objects_t)
            else:
                idx = self.object_idx[target]
                t = objects_t[idx]
                new_t = (t[0], robot_name, -1, -1)
                new_objects = objects_t[:idx] + (new_t,) + objects_t[idx + 1:]
                return (robots_t, new_objects)

        if op == "put":
            r_idx = self.robot_idx[robot_name]
            r = robots_t[r_idx]
            row, col = r[2], r[3]
            if target in self.robot_idx:
                idx = self.robot_idx[target]
                t = robots_t[idx]
                new_t = (t[0], "", row, col)
                new_robots = robots_t[:idx] + (new_t,) + robots_t[idx + 1:]
                return (new_robots, objects_t)
            else:
                idx = self.object_idx[target]
                t = objects_t[idx]
                new_t = (t[0], "", row, col)
                new_objects = objects_t[:idx] + (new_t,) + objects_t[idx + 1:]
                return (robots_t, new_objects)

        raise ValueError(f"Azione non riconosciuta: {action}")

    def goal_test(self, state):
        robots_t, objects_t = state
        gr = self.goal_robots
        go = self.goal_objects
        for i, r in enumerate(robots_t):
            if r[1] or (r[2], r[3]) != gr[i]:
                return False
        for i, o in enumerate(objects_t):
            if o[1] or (o[2], o[3]) != go[i]:
                return False
        return True

    def path_cost(self, old_cost, state1, action, state2):
        op = action[1]
        if op[0] == "m":  # move*
            return old_cost + self._cost_move
        if op == "get":
            return old_cost + self._cost_get
        return old_cost + self._cost_put

    # ---- euristiche ----

    def h1(self, node):
        """Manhattan max, ottimizzata."""
        state = node.state
        robots_t, objects_t = state
        gr = self.goal_robots
        go = self.goal_objects
        max_d = 0

        for i, r in enumerate(robots_t):
            holder = r[1]
            if holder:
                # Robot trasportato: usa posizione effettiva
                row, col = self._effective_pos(state, holder, r[2], r[3])
            else:
                row, col = r[2], r[3]
            g_row, g_col = gr[i]
            d = abs(row - g_row) + abs(col - g_col)
            if d > max_d:
                max_d = d

        for i, o in enumerate(objects_t):
            holder = o[1]
            if holder:
                row, col = self._effective_pos(state, holder, o[2], o[3])
            else:
                row, col = o[2], o[3]
            g_row, g_col = go[i]
            d = abs(row - g_row) + abs(col - g_col)
            if d > max_d:
                max_d = d

        return max_d

    def h2(self, node):
        """Costo minimo di consegna geometrico, ottimizzata."""
        state = node.state
        robots_t, objects_t = state
        go = self.goal_objects
        total = 0

        # Posizioni dei robot non trasportati
        rps = []
        for r in robots_t:
            if not r[1]:
                rps.append((r[2], r[3]))

        for i, o in enumerate(objects_t):
            holder = o[1]
            g_row, g_col = go[i]

            if not holder:
                obj_row, obj_col = o[2], o[3]
                # Salta gli oggetti già a posto
                if obj_row == g_row and obj_col == g_col:
                    continue
            else:
                obj_row, obj_col = self._effective_pos(state, holder, o[2], o[3])

            dist_to_goal = abs(obj_row - g_row) + abs(obj_col - g_col)

            # min() esplicito su loop, no generator expression
            min_d = 0
            if rps:
                min_d = 1 << 30  # sentinel grande
                for r_row, r_col in rps:
                    d = abs(obj_row - r_row) + abs(obj_col - r_col)
                    if d < min_d:
                        min_d = d

            total += min_d + dist_to_goal

        return total

    def h3(self, node):
        """Costo azioni obbligatorie (non geometrica), ottimizzata."""
        robots_t, objects_t = node.state
        gr = self.goal_robots
        go = self.goal_objects
        total = 0
        cost_get = self._cost_get
        cost_put = self._cost_put
        cost_move = self._cost_move

        for i, o in enumerate(objects_t):
            if o[1]:
                total += cost_put
            else:
                g = go[i]
                if o[2] != g[0] or o[3] != g[1]:
                    total += cost_get + cost_put

        for i, r in enumerate(robots_t):
            g = gr[i]
            if r[2] != g[0] or r[3] != g[1]:
                total += cost_move

        return total

    def hmax12(self, node):
        a = self.h1(node)
        b = self.h2(node)
        return a if a > b else b

    def hmax23(self, node):
        b = self.h2(node)
        c = self.h3(node)
        return b if b > c else c


class Nodo:
    """
    Versione con __slots__ per ridurre memoria e tempo di accesso agli attributi.
    `__lt__` ritorna sempre False: nel codice usiamo (priorità, contatore, nodo)
    nell'heap, e il contatore è unico, quindi il fallback su Nodo non avviene.
    """
    __slots__ = ('state', 'parent', 'action', 'path_cost', 'depth')

    def __init__(self, state, parent=None, action=None, path_cost=0, depth=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.path_cost = path_cost
        self.depth = depth

    def child_node(self, problem, action):
        next_state = problem.result(self.state, action)
        next_cost = problem.path_cost(self.path_cost, self.state, action, next_state)
        return Nodo(next_state, self, action, next_cost, self.depth + 1)

    def path(self):
        nodes = []
        cur = self
        while cur is not None:
            nodes.append(cur)
            cur = cur.parent
        nodes.reverse()
        return nodes

    def solution(self):
        return [n.action for n in self.path()[1:]]

    def expand(self, problem):
        return [self.child_node(problem, a) for a in problem.actions(self.state)]

    def __eq__(self, other):
        return isinstance(other, Nodo) and self.state == other.state

    def __hash__(self):
        return hash(self.state)

    def __lt__(self, other):
        return False


# ---- Search routines (interfaccia compatibile con la versione originale) ----

def runtime_status(start_time, timeout_seconds, max_reached, reached_count, stop_callback):
    if stop_callback is not None and stop_callback():
        return "stopped", "Ricerca arrestata dall'utente."
    if timeout_seconds is not None and (time.perf_counter() - start_time) >= timeout_seconds:
        return "timeout", "Timeout raggiunto."
    if max_reached is not None and reached_count > max_reached:
        return "limit", "Limite massimo di stati raggiunti."
    return None


def breadth_first_search(problem, timeout_seconds=None, max_reached=300000, stop_callback=None):
    name = "BFS"
    start = time.perf_counter()
    node = Nodo(problem.initial)

    if problem.goal_test(node.state):
        return RisultatoRicerca(name, "success", node, 0.0, 0, 1, 0)

    frontier = deque([node])
    frontier_states = {node.state}
    explored = set()
    expanded = 0
    reached = 1

    while frontier:
        stop = runtime_status(start, timeout_seconds, max_reached, reached, stop_callback)
        if stop:
            status, msg = stop
            return RisultatoRicerca(name, status, None, time.perf_counter() - start, expanded, reached, len(frontier), msg)

        node = frontier.popleft()
        frontier_states.discard(node.state)
        expanded += 1
        explored.add(node.state)

        for child in node.expand(problem):
            cs = child.state
            if cs not in explored and cs not in frontier_states:
                reached += 1
                if problem.goal_test(cs):
                    return RisultatoRicerca(name, "success", child, time.perf_counter() - start, expanded, reached, len(frontier))
                frontier.append(child)
                frontier_states.add(cs)

    return RisultatoRicerca(name, "failure", None, time.perf_counter() - start, expanded, reached, 0, "Nessuna soluzione trovata.")


def best_first_graph_search(problem, f, name, timeout_seconds=None, max_reached=300000, stop_callback=None):
    start = time.perf_counter()
    node = Nodo(problem.initial)
    counter = 0
    fp = f(node)
    frontier = [(fp, counter, node)]
    frontier_priorities = {node.state: fp}
    explored = set()
    expanded = 0
    reached = 1

    while frontier:
        stop = runtime_status(start, timeout_seconds, max_reached, reached, stop_callback)
        if stop:
            status, msg = stop
            return RisultatoRicerca(name, status, None, time.perf_counter() - start, expanded, reached, len(frontier), msg)

        priority, _, node = heapq.heappop(frontier)
        if frontier_priorities.get(node.state) != priority:
            continue
        frontier_priorities.pop(node.state, None)

        if problem.goal_test(node.state):
            return RisultatoRicerca(name, "success", node, time.perf_counter() - start, expanded, reached, len(frontier))

        explored.add(node.state)
        expanded += 1

        for child in node.expand(problem):
            cs = child.state
            if cs in explored:
                continue
            cp = f(child)
            old = frontier_priorities.get(cs)
            if old is None:
                reached += 1
                counter += 1
                frontier_priorities[cs] = cp
                heapq.heappush(frontier, (cp, counter, child))
            elif cp < old:
                counter += 1
                frontier_priorities[cs] = cp
                heapq.heappush(frontier, (cp, counter, child))

    return RisultatoRicerca(name, "failure", None, time.perf_counter() - start, expanded, reached, 0, "Nessuna soluzione trovata.")


def astar_search(problem, heuristic, name, timeout_seconds=None, max_reached=300000, stop_callback=None):
    return best_first_graph_search(
        problem,
        lambda n: n.path_cost + heuristic(n),
        name, timeout_seconds, max_reached, stop_callback,
    )

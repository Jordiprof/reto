"""Indice de vectores propio: SQLite (biblioteca estandar) + numpy.

POR QUE EXISTE (23/12/2026). Hasta hoy esto lo hacia ChromaDB. La ultima
version (1.5.9) tiene cuatro CVE sin parche y obliga a instalar `orjson`, con
otros cuatro. Aqui solo se usaba para guardar unos miles de vectores y sacar
los mas parecidos, y eso cabe en este fichero sin arrastrar un servidor web, un
cliente de Kubernetes ni telemetria.

La busqueda es EXACTA: compara la consulta con todos los vectores. ChromaDB usa
un grafo aproximado (HNSW) que solo compensa con cientos de miles de entradas.

PRIVACIDAD (RNF-06): la tabla no tiene columna para el texto. Solo caben el
vector y el puntero al mensaje (fichero + posicion), mas los metadatos que ya se
guardaban en claro. Quien llama es responsable del cerrojo entre hilos (rag.py)
y entre procesos (cerrojo.py).
"""
import sqlite3
from pathlib import Path

import numpy as np

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS vectores (
    id      TEXT PRIMARY KEY,
    fichero TEXT NOT NULL,
    indice  INTEGER NOT NULL,
    rol     TEXT NOT NULL,
    fecha   TEXT NOT NULL,
    nombre  TEXT NOT NULL,
    vector  BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS por_fichero ON vectores (fichero);
"""

_CAMPOS = ("fichero", "indice", "rol", "fecha", "nombre")

# float32 en little-endian, escrito a proposito: el fichero significa lo mismo
# en cualquier maquina.
_TIPO = np.dtype("<f4")


def _normalizar(vectores) -> np.ndarray:
    """Vectores de longitud 1, para que el producto escalar SEA el coseno.

    Importa la DIRECCION y no el tamaño (verificado el 24/07: con distancia
    euclidea "programacion" rankeaba mal; con coseno acierta). Un vector de
    ceros se queda en ceros: su distancia a todo es 1, "sin parecido".
    """
    matriz = np.asarray(vectores, dtype=_TIPO)
    if matriz.ndim != 2 or not np.isfinite(matriz).all():
        raise ValueError("los vectores deben ser una lista de listas de numeros finitos")
    normas = np.linalg.norm(matriz, axis=1, keepdims=True)
    return np.divide(matriz, normas, out=np.zeros_like(matriz), where=normas > 0)


class IndiceVectores:
    """Vectores + punteros en un fichero SQLite."""

    def __init__(self, ruta: Path) -> None:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        # check_same_thread=False: el bot indexa desde otro hilo
        # (asyncio.to_thread). Las llamadas van siempre bajo rag._cerrojo.
        self._conexion = sqlite3.connect(ruta, check_same_thread=False)
        self._conexion.executescript(_ESQUEMA)

    def contar(self) -> int:
        return self._conexion.execute("SELECT COUNT(*) FROM vectores").fetchone()[0]

    def ids(self, fichero: str | None = None) -> set[str]:
        """Ids guardados: todos, o solo los de una conversacion."""
        if fichero is None:
            filas = self._conexion.execute("SELECT id FROM vectores")
        else:
            filas = self._conexion.execute(
                "SELECT id FROM vectores WHERE fichero = ?", (fichero,)
            )
        return {fila[0] for fila in filas}

    def añadir(self, ids: list[str], vectores: list, metadatos: list[dict]) -> None:
        """Guarda todo o nada. Un id repetido se ignora: ya estaba indexado."""
        matriz = _normalizar(vectores)
        filas = [
            (id_, *(meta[campo] for campo in _CAMPOS), vector.tobytes())
            for id_, meta, vector in zip(ids, metadatos, matriz, strict=True)
        ]
        with self._conexion:
            self._conexion.executemany(
                "INSERT OR IGNORE INTO vectores VALUES (?, ?, ?, ?, ?, ?, ?)", filas
            )

    def olvidar(self, fichero: str) -> int:
        """Borra los vectores de una conversacion. Devuelve cuantos habia."""
        with self._conexion:
            return self._conexion.execute(
                "DELETE FROM vectores WHERE fichero = ?", (fichero,)
            ).rowcount

    def buscar(self, vector: list[float], n: int) -> tuple[list[dict], list[float]]:
        """Los n mas parecidos: (metadatos, distancias), de mas a menos cerca.

        Distancia coseno: 0 es la misma direccion, 1 sin relacion, 2 opuesta.
        Se saltan los vectores de otra longitud: solo pueden venir de un modelo
        de embeddings distinto, y no son comparables.
        """
        consulta = _normalizar([vector])[0]
        filas = self._conexion.execute(
            "SELECT fichero, indice, rol, fecha, nombre, vector FROM vectores "
            "WHERE length(vector) = ? ORDER BY rowid",
            (consulta.nbytes,),
        ).fetchall()
        if not filas or n <= 0:
            return [], []
        matriz = np.frombuffer(b"".join(fila[-1] for fila in filas), dtype=_TIPO)
        distancias = 1.0 - matriz.reshape(len(filas), -1) @ consulta
        # stable: a igual distancia, gana el que se indexo antes.
        orden = np.argsort(distancias, kind="stable")[:n]
        return (
            [dict(zip(_CAMPOS, filas[i][:-1], strict=True)) for i in orden],
            [float(distancias[i]) for i in orden],
        )

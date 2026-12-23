# Tests de src/incrustador.py, que sustituye a fastembed desde el 23/12/2026.
# No cargan el modelo real (~220MB): se finge el tokenizador y la sesion ONNX.
# La igualdad con fastembed se comprobo a mano ese dia: 304 textos, diferencia 0.
import re
from types import SimpleNamespace

import numpy as np

from src import incrustador
from src.incrustador import Incrustador, _media


def test_la_media_ignora_el_relleno():
    """Si el relleno contara, el vector de un texto dependeria de lo largos que
    fueran los DEMAS textos de su lote."""
    salida = np.array([[[2.0, 4.0], [4.0, 8.0], [99.0, 99.0]]], dtype=np.float32)

    media = _media(salida, np.array([[1, 1, 0]]))

    assert media.tolist() == [[3.0, 6.0]]
    assert media.dtype == np.float32


def test_un_texto_sin_palabras_no_divide_entre_cero():
    assert _media(np.ones((1, 2, 2), dtype=np.float32), np.array([[0, 0]])).tolist() == [[0, 0]]


def test_embed_reparte_en_lotes_y_conserva_el_orden(monkeypatch):
    lotes = []

    def codificar(textos):
        lotes.append(len(textos))
        return [SimpleNamespace(ids=[int(t)], attention_mask=[1]) for t in textos]

    def ejecutar(_, datos):
        # Solo recibe las entradas que el modelo declara.
        assert set(datos) == {"input_ids", "attention_mask"}
        return [datos["input_ids"][:, :, np.newaxis].astype(np.float32)]

    modelo = Incrustador.__new__(Incrustador)
    modelo._tokenizador = SimpleNamespace(encode_batch=codificar)
    modelo._sesion = SimpleNamespace(run=ejecutar)
    modelo._entradas = {"input_ids", "attention_mask"}
    monkeypatch.setattr(incrustador, "_LOTE", 2)

    vectores = [v.tolist() for v in modelo.embed(["5", "6", "7"])]

    assert vectores == [[5.0], [6.0], [7.0]]
    assert lotes == [2, 1]
    assert list(modelo.embed([])) == []


def test_la_revision_del_modelo_es_un_commit_fijo():
    """Una rama ("main") dejaria que otro cambiara el modelo sin avisar."""
    assert re.fullmatch(r"[0-9a-f]{40}", incrustador.REVISION)

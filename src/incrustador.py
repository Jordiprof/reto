"""Convierte texto en vectores con un modelo ONNX local, sin salir de la maquina.

POR QUE EXISTE (23/12/2026). Hasta hoy esto lo hacia `fastembed`, que obliga a
instalar `pillow` para modelos de IMAGENES que este proyecto no usa. `pillow`
tenia un aviso de seguridad sin version corregida (CVE-2026-137940). Aqui se
hace lo mismo con las piezas que fastembed ya usaba por debajo, y da los mismos
vectores: el indice guardado sigue valiendo.

La revision del modelo va FIJADA por commit: si alguien cambia los ficheros en
Hugging Face, aqui se sigue bajando exactamente el modelo que se probo.
"""
from collections.abc import Iterator
from pathlib import Path

import numpy as np

REPOSITORIO = "qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q"
REVISION = "faf4aa4225822f3bc6376869cb1164e8e3feedd0"

# Lo que admite el modelo (model_max_length de su tokenizer_config.json). Lo que
# pase de aqui se corta.
_MAX_TOKENS = 128
_RELLENO, _ID_RELLENO = "<pad>", 1
_LOTE = 256


class Incrustador:
    """Modelo cargado en memoria (~220 MB). Se crea una vez y se reutiliza."""

    def __init__(self, carpeta_cache: Path) -> None:
        # Imports perezosos: son pesados y muchos tests no tocan el RAG.
        import onnxruntime
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        def fichero(nombre: str) -> str:
            # Con un commit como revision, si ya esta en la cache no usa la red.
            return hf_hub_download(
                REPOSITORIO, nombre, revision=REVISION, cache_dir=str(carpeta_cache)
            )

        self._tokenizador = Tokenizer.from_file(fichero("tokenizer.json"))
        self._tokenizador.enable_truncation(max_length=_MAX_TOKENS)
        self._tokenizador.enable_padding(pad_id=_ID_RELLENO, pad_token=_RELLENO)
        self._sesion = onnxruntime.InferenceSession(
            fichero("model_optimized.onnx"), providers=["CPUExecutionProvider"]
        )
        self._entradas = {entrada.name for entrada in self._sesion.get_inputs()}

    def embed(self, textos: list[str]) -> Iterator[np.ndarray]:
        """Un vector por texto, en el mismo orden."""
        for inicio in range(0, len(textos), _LOTE):
            fichas = self._tokenizador.encode_batch(textos[inicio : inicio + _LOTE])
            mascara = np.array([f.attention_mask for f in fichas], dtype=np.int64)
            datos = {
                "input_ids": np.array([f.ids for f in fichas], dtype=np.int64),
                "attention_mask": mascara,
                "token_type_ids": np.zeros_like(mascara),
            }
            salida = self._sesion.run(
                None, {n: v for n, v in datos.items() if n in self._entradas}
            )[0]
            yield from _media(salida, mascara)


def _media(salida: np.ndarray, mascara: np.ndarray) -> np.ndarray:
    """Media de los vectores de cada palabra, sin contar el relleno.

    Es lo que piden los modelos sentence-transformers ("mean pooling").
    """
    pesos = mascara[:, :, np.newaxis]
    suma = (salida * pesos).sum(axis=1)
    return (suma / np.maximum(pesos.sum(axis=1), 1e-9)).astype(salida.dtype)

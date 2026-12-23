# Tests del indice de vectores propio (src/indice_vectores.py), que sustituye a
# ChromaDB desde el 23/12/2026. test_rag.py prueba la memoria entera; aqui se
# prueban las piezas que antes garantizaba la libreria y ahora son nuestras.
import pytest

from src.indice_vectores import IndiceVectores


def _meta(fichero="a.json", indice=1, **cambios):
    base = {"fichero": fichero, "indice": indice, "rol": "user", "fecha": "", "nombre": ""}
    return base | cambios


@pytest.fixture
def indice(tmp_path):
    return IndiceVectores(tmp_path / "carpeta_nueva" / "vectores.db")


@pytest.mark.requisito("RF-12")
def test_ordena_por_direccion_y_no_por_tamaño(indice):
    """Distancia coseno. El vector largo apunta igual que la consulta; con
    distancia euclidea ganaria el corto, que apunta a otro sitio."""
    indice.añadir(
        ["corto", "largo", "opuesto"],
        [[0.5, 0.5], [100.0, 0.0], [-1.0, 0.0]],
        [_meta(indice=1), _meta(indice=2), _meta(indice=3)],
    )

    metadatos, distancias = indice.buscar([1.0, 0.0], n=3)

    assert [m["indice"] for m in metadatos] == [2, 1, 3]
    assert distancias == pytest.approx([0.0, 1 - 0.5**0.5, 2.0], abs=1e-6)


def test_devuelve_como_mucho_n_y_nada_si_esta_vacio(indice):
    assert indice.buscar([1.0, 0.0], n=5) == ([], [])
    indice.añadir(["a", "b"], [[1.0, 0.0], [0.0, 1.0]], [_meta(), _meta(indice=2)])

    assert len(indice.buscar([1.0, 0.0], n=1)[0]) == 1
    assert len(indice.buscar([1.0, 0.0], n=9)[0]) == 2
    assert indice.buscar([1.0, 0.0], n=0) == ([], [])


@pytest.mark.requisito("RNF-06")
def test_lo_guardado_sobrevive_a_cerrar_y_abrir(tmp_path):
    """Es la memoria PERMANENTE: otro proceso tiene que encontrar lo mismo."""
    ruta = tmp_path / "vectores.db"
    IndiceVectores(ruta).añadir(["a"], [[3.0, 4.0]], [_meta(nombre="médico", rol="assistant")])

    metadatos, distancias = IndiceVectores(ruta).buscar([3.0, 4.0], n=1)

    assert metadatos == [_meta(nombre="médico", rol="assistant")]
    assert distancias == pytest.approx([0.0], abs=1e-6)


def test_un_id_repetido_no_duplica_ni_pisa(indice):
    indice.añadir(["a"], [[1.0, 0.0]], [_meta()])
    indice.añadir(["a", "b"], [[0.0, 1.0], [0.0, 1.0]], [_meta(), _meta(indice=2)])

    assert indice.contar() == 2
    assert indice.buscar([1.0, 0.0], n=1)[0][0]["indice"] == 1


def test_olvidar_quita_solo_esa_conversacion(indice):
    """El nombre se compara entero y como dato, no como patron ni como SQL."""
    raro = "a' OR '1'='1.json"
    indice.añadir(
        ["1", "2", "3"], [[1.0, 0.0]] * 3, [_meta("a.json"), _meta("aa.json"), _meta(raro)]
    )

    assert indice.olvidar(raro) == 1
    assert indice.olvidar("%.json") == 0
    assert indice.olvidar("a.json") == 1
    assert indice.ids() == {"2"}
    assert indice.ids("aa.json") == {"2"}


@pytest.mark.parametrize("malo", [[[float("nan"), 1.0]], [[float("inf"), 1.0]], [1.0, 2.0]])
def test_un_vector_invalido_no_entra(indice, malo):
    """Un NaN guardado estropearia el orden de TODAS las busquedas."""
    with pytest.raises(ValueError):
        indice.añadir(["a"], malo, [_meta()])
    assert indice.contar() == 0


def test_guarda_todo_o_nada(indice):
    """Un lote con menos metadatos que vectores no deja el indice a medias."""
    with pytest.raises(ValueError):
        indice.añadir(["a", "b"], [[1.0, 0.0], [0.0, 1.0]], [_meta()])
    assert indice.contar() == 0


def test_vector_de_ceros_y_de_otro_modelo(indice):
    """Ceros: sin parecido, pero no revienta. Otra longitud: se salta, porque
    solo puede venir de otro modelo de embeddings."""
    indice.añadir(["ceros"], [[0.0, 0.0]], [_meta()])
    indice.añadir(["otro"], [[1.0, 0.0, 0.0]], [_meta(indice=2)])

    metadatos, distancias = indice.buscar([1.0, 0.0], n=5)

    assert [m["indice"] for m in metadatos] == [1]
    assert distancias == [1.0]

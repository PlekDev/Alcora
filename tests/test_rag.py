from alcora.rag import LegalRetriever, get_fragment_map, load_legal_corpus


def test_base_legal_tiene_fuentes_y_urls_oficiales() -> None:
    corpus = load_legal_corpus()
    assert len(corpus) >= 15
    renta = [f for f in corpus if f.case_type == "renta"]
    consumidor = [f for f in corpus if f.case_type == "consumidor"]
    assert len(renta) >= 8
    assert len(consumidor) >= 10
    for frag in corpus:
        assert frag.source_url.startswith("https://")
        assert frag.text.strip()
        assert frag.article.strip()


def test_rag_renta_recupera_devolucion_deposito_jalisco() -> None:
    retriever = LegalRetriever()
    hits = retriever.search(
        "el arrendador no devuelve el deposito al terminar contrato", case_type="renta", top_k=4
    )
    ids = {h.citation_id for h in hits}
    assert "ccjal-1995-vii" in ids
    assert all(h.case_type == "renta" for h in hits)


def test_rag_consumidor_recupera_lfpc_relevante() -> None:
    retriever = LegalRetriever()
    hits = retriever.search(
        "compra en linea no llego quiero reembolso ante profeco", case_type="consumidor", top_k=5
    )
    ids = {h.citation_id for h in hits}
    assert ids & {"lfpc-7", "lfpc-76bis", "lfpc-92bis", "lfpc-99"}
    assert all(h.case_type == "consumidor" for h in hits)


def test_fragment_map_sin_duplicados() -> None:
    corpus = load_legal_corpus()
    fmap = get_fragment_map()
    assert len(fmap) == len(corpus)

from __future__ import annotations
import re
from typing import Dict, List, Tuple
from rapidfuzz import fuzz, process

BENEF_CONCEPTS = {
    "identifier": [
        "id_pessoa", "id pessoa", "cpf", "cpf_u", "id_usuario", "matricula", "carteirinha", "beneficiario",
        "cpf_u", "carteirinha"
    ],
    "data_inclusao": [
        "data inclusao", "data inclusão", "inclusao", "entrada", "dt inclusao", "data_entrada",
        "data inclusao", "data inclusao "
    ],
    "data_inativacao": [
        "data inativacao", "data inativação", "inativacao", "dt inativacao", "data exclusao", "exclusao",
        "data inativacao", "data inativacao "
    ],
}

FICHA_CONCEPTS = {
    "identifier": [
        "id_pessoa", "id pessoa", "cpf", "cpf_u", "id_usuario", "beneficiario",
        "id_pessoa_usuario", "id_usuario", "cpf_u"
    ],
    "atendimento": ["atendimento", "data atendimento", "dt atendimento", "data_evento", "data evento", "atendimento"],
    "custos": ["custos", "custo", "valor", "valor_total", "vlr", "valor guia", "custos"],
    "qtde_usada": ["qtde usada", "qtd usada", "quantidade", "qtde", "qtd", "qtde_usada", "qtdade usada", "qtdade_usada"],
    "chv_internamento": ["chv_internamento", "internamento", "id internamento", "chv internamento", "chave internamento", "chv_internamento"],
    "agrupamento_assistencial": ["agrupamento_assistencial_g", "agrupamento assistencial", "tipo atendimento", "grupo assistencial", "agrup_assistencial_g"],
    "codigo_servico": ["codigo_servico", "código serviço", "cod servico", "procedimento", "tuss", "cod_procedimento", "codigo_servico"],
    "descricao_servico": ["descricao_servico", "descrição serviço", "descricao", "procedimento_desc", "nome_servico", "servico", "serviço"],
}

def _norm(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"[^a-z0-9_ çãáàâéêíóôõúü/-]", "", s)
    return s

def suggest_mapping(columns: List[str], concepts: Dict[str, List[str]], limit: int = 5) -> Dict[str, List[Tuple[str, int]]]:
    cols_norm = {_norm(c): c for c in columns}
    keys = list(cols_norm.keys())

    out: Dict[str, List[Tuple[str, int]]] = {}
    for concept, synonyms in concepts.items():
        candidates = []
        for syn in synonyms:
            syn_n = _norm(syn)
            matches = process.extract(syn_n, keys, scorer=fuzz.WRatio, limit=limit)
            for k, score, _ in matches:
                candidates.append((cols_norm[k], int(score)))
        best = {}
        for col, score in candidates:
            best[col] = max(best.get(col, 0), score)
        out[concept] = sorted(best.items(), key=lambda x: x[1], reverse=True)[:limit]
    return out

def apply_mapping(df, mapping: Dict[str, str]):
    inv = {v: k for k, v in mapping.items() if v}
    return df.rename(columns=inv)

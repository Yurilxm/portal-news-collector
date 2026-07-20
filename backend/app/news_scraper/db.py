"""Schema SQLite e operações CRUD para portais, máscaras e notícias."""

import json
import sqlite3
from contextlib import contextmanager

from ..config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS portais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    url_listagem TEXT NOT NULL UNIQUE,
    dias_retroativos INTEGER NOT NULL DEFAULT 7,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS masks (
    portal_id INTEGER PRIMARY KEY REFERENCES portais(id) ON DELETE CASCADE,
    link_selector TEXT,
    title_selector TEXT,
    date_selector TEXT,
    author_selector TEXT,
    body_selector TEXT,
    confianca_json TEXT,
    atualizado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS noticias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    portal_id INTEGER NOT NULL REFERENCES portais(id) ON DELETE CASCADE,
    url TEXT NOT NULL UNIQUE,
    titulo TEXT,
    data_publicacao TEXT,
    data_desconhecida INTEGER NOT NULL DEFAULT 0,
    autor TEXT,
    conteudo TEXT,
    imagem_url TEXT,
    arquivo_path TEXT,
    coletado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS midias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    noticia_id INTEGER NOT NULL REFERENCES noticias(id) ON DELETE CASCADE,
    tipo TEXT NOT NULL,
    url TEXT NOT NULL
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _migrar_schema(conn):
    """Adiciona colunas novas em bancos já existentes (CREATE TABLE IF NOT
    EXISTS não altera tabelas que já existem)."""
    colunas = {row["name"] for row in conn.execute("PRAGMA table_info(noticias)")}
    if "imagem_url" not in colunas:
        conn.execute("ALTER TABLE noticias ADD COLUMN imagem_url TEXT")
    if "resumo" not in colunas:
        conn.execute("ALTER TABLE noticias ADD COLUMN resumo TEXT")


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrar_schema(conn)


# ---------- Portais ----------

def add_portal(nome, url_listagem, dias_retroativos=7, ativo=True):
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO portais (nome, url_listagem, dias_retroativos, ativo) VALUES (?, ?, ?, ?)",
            (nome, url_listagem, dias_retroativos, int(ativo)),
        )
        return cur.lastrowid


def update_portal(portal_id, nome, url_listagem, dias_retroativos, ativo):
    with get_conn() as conn:
        conn.execute(
            "UPDATE portais SET nome=?, url_listagem=?, dias_retroativos=?, ativo=? WHERE id=?",
            (nome, url_listagem, dias_retroativos, int(ativo), portal_id),
        )


def delete_portal(portal_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM portais WHERE id=?", (portal_id,))


def list_portais(apenas_ativos=False):
    query = "SELECT * FROM portais"
    if apenas_ativos:
        query += " WHERE ativo=1"
    query += " ORDER BY nome"
    with get_conn() as conn:
        return [dict(row) for row in conn.execute(query)]


def get_portal(portal_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM portais WHERE id=?", (portal_id,)).fetchone()
        return dict(row) if row else None


# ---------- Masks ----------

def save_mask(portal_id, link_selector, title_selector, date_selector,
              author_selector, body_selector, confianca=None):
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO masks (portal_id, link_selector, title_selector, date_selector,
                                author_selector, body_selector, confianca_json, atualizado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(portal_id) DO UPDATE SET
                link_selector=excluded.link_selector,
                title_selector=excluded.title_selector,
                date_selector=excluded.date_selector,
                author_selector=excluded.author_selector,
                body_selector=excluded.body_selector,
                confianca_json=excluded.confianca_json,
                atualizado_em=datetime('now')
            """,
            (portal_id, link_selector, title_selector, date_selector,
             author_selector, body_selector, json.dumps(confianca or {})),
        )


def get_mask(portal_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM masks WHERE portal_id=?", (portal_id,)).fetchone()
        return dict(row) if row else None


# ---------- Notícias ----------

def noticia_existe(url):
    with get_conn() as conn:
        row = conn.execute("SELECT 1 FROM noticias WHERE url=?", (url,)).fetchone()
        return row is not None


def listar_arquivos_noticias(portal_ids=None):
    query = "SELECT arquivo_path FROM noticias WHERE arquivo_path IS NOT NULL"
    params = []
    if portal_ids:
        placeholders = ",".join("?" * len(portal_ids))
        query += f" AND portal_id IN ({placeholders})"
        params.extend(portal_ids)
    with get_conn() as conn:
        return [row["arquivo_path"] for row in conn.execute(query, params)]


def apagar_noticias(portal_ids=None):
    """Apaga notícias do banco. Se `portal_ids` for informado, apaga só
    dessses portais; senão, apaga todas. Devolve quantas linhas foram removidas."""
    query = "DELETE FROM noticias"
    params = []
    if portal_ids:
        placeholders = ",".join("?" * len(portal_ids))
        query += f" WHERE portal_id IN ({placeholders})"
        params.extend(portal_ids)
    with get_conn() as conn:
        cur = conn.execute(query, params)
        return cur.rowcount


def add_noticia(portal_id, url, titulo, data_publicacao, data_desconhecida,
                 autor, conteudo, imagem_url, arquivo_path, resumo=None):
    """Insere a notícia e devolve o id dela (ou None se já existia)."""
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO noticias
                (portal_id, url, titulo, data_publicacao, data_desconhecida, autor, conteudo, imagem_url, arquivo_path, resumo)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (portal_id, url, titulo, data_publicacao, int(data_desconhecida),
             autor, conteudo, imagem_url, arquivo_path, resumo),
        )
        return cur.lastrowid if cur.rowcount else None


def get_noticia(noticia_id):
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT n.*, p.nome AS portal_nome
            FROM noticias n
            JOIN portais p ON p.id = n.portal_id
            WHERE n.id = ?
            """,
            (noticia_id,),
        ).fetchone()
        return dict(row) if row else None


def update_noticia_resumo(noticia_id, resumo):
    with get_conn() as conn:
        conn.execute("UPDATE noticias SET resumo=? WHERE id=?", (resumo, noticia_id))


def add_midias(noticia_id, imagens=None, videos=None):
    with get_conn() as conn:
        for url in imagens or []:
            conn.execute("INSERT INTO midias (noticia_id, tipo, url) VALUES (?, 'imagem', ?)", (noticia_id, url))
        for url in videos or []:
            conn.execute("INSERT INTO midias (noticia_id, tipo, url) VALUES (?, 'video', ?)", (noticia_id, url))


def midias_por_noticias(noticia_ids):
    """Devolve {noticia_id: {"imagens": [...], "videos": [...]}} numa única
    query — evita N+1 ao listar notícias paginadas."""
    if not noticia_ids:
        return {}
    placeholders = ",".join("?" * len(noticia_ids))
    query = f"SELECT noticia_id, tipo, url FROM midias WHERE noticia_id IN ({placeholders})"
    resultado = {}
    with get_conn() as conn:
        for row in conn.execute(query, noticia_ids):
            entrada = resultado.setdefault(row["noticia_id"], {"imagens": [], "videos": []})
            chave = "imagens" if row["tipo"] == "imagem" else "videos"
            entrada[chave].append(row["url"])
    return resultado


ORDENACOES = {
    "coletado_desc": "n.coletado_em DESC",
    "data_desc": "n.data_publicacao IS NULL, n.data_publicacao DESC",
    "data_asc": "n.data_publicacao IS NULL, n.data_publicacao ASC",
}


def _query_noticias_base(portal_ids=None, data_inicio=None, data_fim=None):
    query = """
        FROM noticias n
        JOIN portais p ON p.id = n.portal_id
        WHERE 1=1
    """
    params = []
    if portal_ids:
        placeholders = ",".join("?" * len(portal_ids))
        query += f" AND n.portal_id IN ({placeholders})"
        params.extend(portal_ids)
    if data_inicio:
        query += " AND (n.data_publicacao IS NULL OR n.data_publicacao >= ?)"
        params.append(data_inicio)
    if data_fim:
        query += " AND (n.data_publicacao IS NULL OR n.data_publicacao <= ?)"
        params.append(data_fim)
    return query, params


def list_noticias(portal_ids=None, data_inicio=None, data_fim=None,
                   ordenar="coletado_desc", agrupar_portal=False, limit=None, offset=0):
    base, params = _query_noticias_base(portal_ids, data_inicio, data_fim)
    query = "SELECT n.*, p.nome AS portal_nome " + base
    ordem = ORDENACOES.get(ordenar, ORDENACOES["coletado_desc"])
    if agrupar_portal:
        ordem = f"p.nome ASC, {ordem}"
    query += f" ORDER BY {ordem}"
    if limit is not None:
        query += " LIMIT ? OFFSET ?"
        params = params + [limit, offset]
    with get_conn() as conn:
        linhas = [dict(row) for row in conn.execute(query, params)]

    midias = midias_por_noticias([l["id"] for l in linhas])
    for linha in linhas:
        entrada = midias.get(linha["id"], {"imagens": [], "videos": []})
        linha["imagens_extra"] = [u for u in entrada["imagens"] if u != linha.get("imagem_url")]
        linha["videos"] = entrada["videos"]
    return linhas


def contar_noticias(portal_ids=None, data_inicio=None, data_fim=None):
    base, params = _query_noticias_base(portal_ids, data_inicio, data_fim)
    query = "SELECT COUNT(*) AS total " + base
    with get_conn() as conn:
        return conn.execute(query, params).fetchone()["total"]


def status_por_portal():
    """Agregados por portal (total, data desconhecida, período, última coleta)
    numa única query — evita buscar o conteúdo de cada notícia só pra contar."""
    query = """
        SELECT
            portal_id,
            COUNT(*) AS total,
            SUM(data_desconhecida) AS desconhecidas,
            MIN(substr(data_publicacao, 1, 10)) AS data_min,
            MAX(substr(data_publicacao, 1, 10)) AS data_max,
            MAX(coletado_em) AS ultima_coleta
        FROM noticias
        GROUP BY portal_id
    """
    with get_conn() as conn:
        return {row["portal_id"]: dict(row) for row in conn.execute(query)}

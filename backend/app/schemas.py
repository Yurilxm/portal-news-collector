"""Modelos Pydantic da API."""

from typing import Any, Optional

from pydantic import BaseModel, Field


class PortalIn(BaseModel):
    nome: str
    url_listagem: str
    dias_retroativos: int = Field(default=7, ge=1, le=365)
    ativo: bool = True


class PortalOut(PortalIn):
    id: int
    criado_em: str


class NoticiaOut(BaseModel):
    id: int
    portal_id: int
    portal_nome: str
    url: str
    titulo: Optional[str]
    data_publicacao: Optional[str]
    data_desconhecida: bool
    autor: Optional[str]
    conteudo: Optional[str]
    resumo: Optional[str] = None
    imagem_url: Optional[str] = None
    imagens_extra: list[str] = []
    videos: list[str] = []
    arquivo_path: Optional[str]
    coletado_em: str


class ApagarNoticiasOut(BaseModel):
    apagadas: int


class NoticiasPaginadoOut(BaseModel):
    total: int
    pagina: int
    tamanho_pagina: int
    total_paginas: int
    itens: list[NoticiaOut]


class StatusPortalOut(BaseModel):
    portal_id: int
    nome: str
    url_listagem: str
    ativo: bool
    dias_retroativos: int
    status: str
    total_noticias: int
    data_desconhecida: int
    periodo_coberto: Optional[str]
    ultima_coleta: Optional[str]
    mascara_detectada_em: Optional[str]
    link_selector: Optional[str]
    title_selector: Optional[str]
    date_selector: Optional[str]
    author_selector: Optional[str]


class StatusResumoOut(BaseModel):
    portais_cadastrados: int
    portais_com_noticias: int
    portais_sem_dados: int
    total_noticias: int
    portais: list[StatusPortalOut]


class JobRefOut(BaseModel):
    job_id: str


class ProgressoOut(BaseModel):
    atual: int
    total: int


class JobOut(BaseModel):
    id: str
    tipo: str
    portal_id: Optional[int]
    status: str
    resultado: Optional[Any] = None
    erro: Optional[str] = None
    logs: list[str] = []
    progresso: ProgressoOut = ProgressoOut(atual=0, total=0)
    criado_em: str
    atualizado_em: str


class OllamaStatusOut(BaseModel):
    habilitado: bool
    base_url: str
    modelo_configurado: str
    online: bool
    versao: Optional[str] = None
    modelo_disponivel: bool
    modelos_instalados: list[str] = []
    erro: Optional[str] = None

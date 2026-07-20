const API_BASE = "http://localhost:8000/api";

const HORAS_OPCOES = [
  { valor: "1", rotulo: "Última 1h" },
  { valor: "5", rotulo: "Últimas 5h" },
  { valor: "10", rotulo: "Últimas 10h" },
  { valor: "24", rotulo: "Últimas 24h" },
  { valor: "48", rotulo: "Últimos 2 dias" },
  { valor: "72", rotulo: "Últimos 3 dias" },
  { valor: "120", rotulo: "Últimos 5 dias" },
];

let portaisCache = [];

// ---------- navegação ----------
document.querySelectorAll("nav button").forEach((btn) => {
  btn.addEventListener("click", () => mostrarSecao(btn.dataset.secao));
});

function mostrarSecao(nome) {
  document.querySelectorAll(".secao").forEach((s) => s.classList.remove("ativa"));
  document.querySelectorAll("nav button").forEach((b) => b.classList.remove("ativo"));
  document.getElementById(`secao-${nome}`).classList.add("ativa");
  document.querySelector(`nav button[data-secao="${nome}"]`).classList.add("ativo");
  if (nome === "portais") carregarPortais();
  if (nome === "noticias") {
    statusPortaisCache = null;
    carregarChipsPortais();
    carregarNoticias();
  }
  if (nome === "status") carregarStatus();
}

// ---------- helpers ----------
async function api(path, options = {}) {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!resp.ok) {
    const detalhe = await resp.json().catch(() => ({}));
    throw new Error(detalhe.detail || `Erro HTTP ${resp.status}`);
  }
  if (resp.status === 204) return null;
  return resp.json();
}

function el(tag, attrs = {}, filhos = []) {
  const node = document.createElement(tag);
  Object.entries(attrs).forEach(([k, v]) => {
    if (k === "text") node.textContent = v;
    else if (k === "html") node.innerHTML = v;
    else node.setAttribute(k, v);
  });
  filhos.forEach((f) => node.appendChild(f));
  return node;
}

function imagemEl(src, classe) {
  const img = el("img", { src, class: classe, loading: "lazy", alt: "" });
  img.addEventListener("error", () => img.remove());
  return img;
}

function criarSelectHoras(rotuloPadrao) {
  const select = el("select", { class: "select-horas" });
  select.appendChild(el("option", { value: "", text: rotuloPadrao }));
  HORAS_OPCOES.forEach((o) => select.appendChild(el("option", { value: o.valor, text: o.rotulo })));
  return select;
}

function criarBarraProgresso() {
  const rotulo = el("span", { class: "progresso-rotulo", text: "Iniciando..." });
  const contagem = el("span", { class: "progresso-contagem" });
  const btnCancelar = el("button", { class: "acao perigo btn-cancelar-job", text: "Cancelar", style: "display:none" });
  const preenchimento = el("div", { class: "barra-progresso-preenchimento indeterminada" });
  const container = el("div", { class: "progresso-job" }, [
    el("div", { class: "progresso-texto" }, [rotulo, el("div", { class: "progresso-direita" }, [contagem, btnCancelar])]),
    el("div", { class: "barra-progresso" }, [preenchimento]),
  ]);
  const barra = { container, rotulo, contagem, preenchimento, btnCancelar, jobIdAtual: null };

  btnCancelar.addEventListener("click", async () => {
    if (!barra.jobIdAtual) return;
    btnCancelar.disabled = true;
    btnCancelar.textContent = "Cancelando...";
    try {
      await api(`/jobs/${barra.jobIdAtual}/cancelar`, { method: "POST" });
    } catch (err) {
      alert(`Erro ao cancelar: ${err.message}`);
      btnCancelar.disabled = false;
      btnCancelar.textContent = "Cancelar";
    }
  });

  return barra;
}

function atualizarBarraProgresso(barra, job) {
  const { atual, total } = job.progresso || { atual: 0, total: 0 };
  barra.preenchimento.className = "barra-progresso-preenchimento";

  if (job.status === "concluido") {
    barra.preenchimento.classList.add("concluida");
    barra.preenchimento.style.width = "100%";
    barra.rotulo.textContent = "Concluído";
    barra.contagem.textContent = total ? `${total} de ${total}` : "";
    return;
  }
  if (job.status === "erro") {
    barra.preenchimento.classList.add("com-erro");
    barra.rotulo.textContent = "Erro";
    return;
  }
  if (job.status === "cancelado") {
    barra.preenchimento.classList.add("cancelada");
    barra.rotulo.textContent = "Cancelado";
    return;
  }

  if (job.tipo === "coletar_todos" || job.tipo === "detectar_todos") {
    // progresso aqui é por PORTAL inteiro, não por notícia/amostra — um
    // portal pode levar minutos entre um incremento e outro. Mantém a barra
    // sempre animada (dá feedback de "ainda trabalhando") e mostra o portal
    // atual no texto, em vez de deixar a barra parada parecendo travada.
    barra.preenchimento.classList.add("indeterminada");
    barra.rotulo.textContent = job.tipo === "detectar_todos"
      ? "Detectando padrão dos portais selecionados..."
      : "Coletando notícias dos portais selecionados...";
    barra.contagem.textContent = total > 0 ? `Portal ${atual} de ${total}` : "";
    return;
  }

  barra.rotulo.textContent = job.tipo === "detectar" ? "Analisando amostras..." : "Coletando notícias...";
  if (total > 0) {
    barra.preenchimento.style.width = `${Math.round((atual / total) * 100)}%`;
    barra.contagem.textContent = `${atual} de ${total}`;
  } else {
    barra.preenchimento.classList.add("indeterminada");
    barra.contagem.textContent = "";
  }
}

async function acompanharJob(jobId, logDiv, barra, aoConcluir) {
  logDiv.style.display = "block";
  logDiv.textContent = "Iniciando...";
  if (barra) {
    barra.jobIdAtual = jobId;
    barra.container.classList.add("ativo");
    barra.preenchimento.className = "barra-progresso-preenchimento indeterminada";
    barra.preenchimento.style.width = "";
    barra.rotulo.textContent = "Iniciando...";
    barra.contagem.textContent = "";
    barra.btnCancelar.style.display = "";
    barra.btnCancelar.disabled = false;
    barra.btnCancelar.textContent = "Cancelar";
  }
  const poll = async () => {
    let job;
    try {
      job = await api(`/jobs/${jobId}`);
    } catch (err) {
      logDiv.textContent = `Erro ao consultar job: ${err.message}`;
      return;
    }
    logDiv.textContent = (job.logs || []).join("\n") || `status: ${job.status}`;
    if (barra) atualizarBarraProgresso(barra, job);
    if (job.status === "concluido" || job.status === "erro" || job.status === "cancelado") {
      if (barra) barra.btnCancelar.style.display = "none";
      logDiv.textContent += job.status === "erro"
        ? `\n\nErro: ${job.erro}`
        : job.status === "cancelado"
        ? `\n\nCancelado pelo usuário.`
        : `\n\nConcluído: ${JSON.stringify(job.resultado)}`;
      // espera um pouco antes de recarregar a lista, senão o card some
      // (e a mensagem final some junto) antes do usuário conseguir ler.
      if (aoConcluir) setTimeout(() => aoConcluir(job), 2000);
      return;
    }
    setTimeout(poll, 1500);
  };
  poll();
}

// ---------- Portais ----------
document.getElementById("form-novo-portal").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  try {
    await api("/portais", {
      method: "POST",
      body: JSON.stringify({
        nome: fd.get("nome"),
        url_listagem: fd.get("url_listagem"),
        dias_retroativos: Number(fd.get("dias_retroativos")),
        ativo: fd.get("ativo") === "on",
      }),
    });
    ev.target.reset();
    ev.target.querySelector('[name="dias_retroativos"]').value = 7;
    ev.target.querySelector('[name="ativo"]').checked = true;
    carregarPortais();
  } catch (err) {
    alert(`Erro ao cadastrar: ${err.message}`);
  }
});

const barraProgressoGeral = criarBarraProgresso();
document.getElementById("progresso-geral-slot").appendChild(barraProgressoGeral.container);

const selectHorasBusca = document.getElementById("horas-busca");
selectHorasBusca.appendChild(el("option", { value: "", text: "Padrão de cada portal" }));
HORAS_OPCOES.forEach((o) => selectHorasBusca.appendChild(el("option", { value: o.valor, text: o.rotulo })));

let portaisBuscaSelecionados = new Set();

function renderizarChipsBusca() {
  const container = document.getElementById("chips-busca-portais");
  container.innerHTML = "";
  [...portaisCache].sort((a, b) => a.nome.localeCompare(b.nome)).forEach((p) => {
    const id = String(p.id);
    const marcado = portaisBuscaSelecionados.has(id);
    const chip = el("button", { type: "button", class: `chip${marcado ? " selecionado" : ""}` }, [
      document.createTextNode(p.nome),
    ]);
    if (!p.ativo) chip.appendChild(el("span", { class: "muted", text: " (inativo)" }));
    chip.addEventListener("click", () => {
      if (portaisBuscaSelecionados.has(id)) portaisBuscaSelecionados.delete(id);
      else portaisBuscaSelecionados.add(id);
      renderizarChipsBusca();
    });
    container.appendChild(chip);
  });
  document.getElementById("btn-limpar-selecao-busca").style.display = portaisBuscaSelecionados.size > 0 ? "" : "none";
}

document.getElementById("btn-limpar-selecao-busca").addEventListener("click", () => {
  portaisBuscaSelecionados.clear();
  renderizarChipsBusca();
});

document.getElementById("btn-coletar-todos").addEventListener("click", async (ev) => {
  ev.target.disabled = true;
  const logDiv = document.getElementById("log-geral");
  const params = new URLSearchParams();
  portaisBuscaSelecionados.forEach((id) => params.append("portal_id", id));
  const horas = document.getElementById("horas-busca").value;
  if (horas) params.set("horas", horas);
  if (document.getElementById("pular-redeteccao-busca").checked) params.set("pular_redeteccao", "true");
  try {
    const { job_id } = await api(`/portais/coletar-todos?${params.toString()}`, { method: "POST" });
    acompanharJob(job_id, logDiv, barraProgressoGeral, () => {
      ev.target.disabled = false;
      carregarPortais();
    });
  } catch (err) {
    alert(`Erro: ${err.message}`);
    ev.target.disabled = false;
  }
});

document.getElementById("btn-detectar-todos").addEventListener("click", async (ev) => {
  ev.target.disabled = true;
  const logDiv = document.getElementById("log-geral");
  const params = new URLSearchParams();
  portaisBuscaSelecionados.forEach((id) => params.append("portal_id", id));
  try {
    const { job_id } = await api(`/portais/detectar-todos?${params.toString()}`, { method: "POST" });
    acompanharJob(job_id, logDiv, barraProgressoGeral, () => {
      ev.target.disabled = false;
      carregarPortais();
    });
  } catch (err) {
    alert(`Erro: ${err.message}`);
    ev.target.disabled = false;
  }
});

async function carregarPortais() {
  const lista = document.getElementById("lista-portais");
  lista.innerHTML = "Carregando...";
  try {
    portaisCache = await api("/portais");
  } catch (err) {
    lista.innerHTML = `<p class="muted">Erro ao carregar portais: ${err.message}. A API está rodando em ${API_BASE}?</p>`;
    return;
  }

  let statusPorPortal = {};
  try {
    const status = await api("/status");
    status.portais.forEach((s) => { statusPorPortal[s.portal_id] = s; });
  } catch {
    // status é só informativo aqui; se falhar, os cards seguem sem o indicador de padrão
  }

  renderizarChipsBusca();
  lista.innerHTML = "";
  if (portaisCache.length === 0) {
    lista.innerHTML = '<p class="vazio">Nenhum portal cadastrado ainda.</p>';
    return;
  }
  portaisCache.forEach((p) => lista.appendChild(cardPortal(p, statusPorPortal[p.id])));
}

function cardPortal(p, statusInfo) {
  const card = el("div", { class: "card" });

  const selectHoras = criarSelectHoras("Janela padrão do portal");

  const padraoDetectado = Boolean(statusInfo && statusInfo.mascara_detectada_em);
  const metaPortal = [
    el("span", { class: `badge ${p.ativo ? "ativo" : "inativo"}`, text: p.ativo ? "ativo" : "inativo" }),
    el("span", { class: "muted", text: `${p.dias_retroativos} dias retroativos` }),
    el("span", { class: `badge ${padraoDetectado ? "ok" : "sem_mascara"}`, text: padraoDetectado ? "padrão detectado" : "padrão não detectado" }),
  ];
  if (padraoDetectado) {
    metaPortal.push(el("span", { class: "muted", text: `em ${statusInfo.mascara_detectada_em}` }));
  }

  const cabecalhoInfo = [
    el("div", { class: "portal-nome", text: p.nome }),
    el("div", { class: "muted", text: p.url_listagem }),
    el("div", { class: "portal-meta" }, metaPortal),
  ];
  if (padraoDetectado && statusInfo.link_selector) {
    cabecalhoInfo.push(el("div", { class: "muted", style: "margin-top:4px", html: `link selector: <span class="codigo">${statusInfo.link_selector}</span>` }));
  }

  const checkPularRedeteccao = el("label", { class: "check-inline", style: "font-size:12.5px" }, [
    el("input", { type: "checkbox" }),
    document.createTextNode("usar só padrão já detectado"),
  ]);
  const inputPularRedeteccao = checkPularRedeteccao.querySelector("input");

  card.appendChild(el("div", { class: "portal-cabecalho" }, [
    el("div", {}, cabecalhoInfo),
    el("div", { class: "botoes-portal" }, [
      selectHoras,
      checkPularRedeteccao,
      botao("Detectar padrão", "secundario", () => {
        api(`/portais/${p.id}/detectar`, { method: "POST" }).then(({ job_id }) => {
          acompanharJob(job_id, logArea, barraProgresso, () => carregarPortais());
        }).catch((err) => alert(err.message));
      }),
      botao("Buscar agora", "secundario", () => {
        const params = new URLSearchParams();
        if (selectHoras.value) params.set("horas", selectHoras.value);
        if (inputPularRedeteccao.checked) params.set("pular_redeteccao", "true");
        api(`/portais/${p.id}/coletar?${params.toString()}`, { method: "POST" }).then(({ job_id }) => {
          acompanharJob(job_id, logArea, barraProgresso, () => carregarPortais());
        }).catch((err) => alert(err.message));
      }),
      botao("Editar", "secundario", () => card.appendChild(formEdicao(p))),
      botao("Excluir", "perigo", async () => {
        if (!confirm(`Excluir o portal "${p.nome}"?`)) return;
        await api(`/portais/${p.id}`, { method: "DELETE" });
        carregarPortais();
      }),
    ]),
  ]));
  const barraProgresso = criarBarraProgresso();
  card.appendChild(barraProgresso.container);
  const logArea = el("div", { class: "log", style: "display:none" });
  card.appendChild(logArea);
  return card;
}

function botao(texto, classe, aoClicar) {
  const b = el("button", { class: `acao ${classe}`, text: texto });
  b.addEventListener("click", aoClicar);
  return b;
}

function formEdicao(p) {
  const form = el("form", { class: "inline", style: "margin-top:10px" });
  form.innerHTML = `
    <label>Nome <input name="nome" value="${p.nome}" required></label>
    <label>URL <input name="url_listagem" value="${p.url_listagem}" required style="width:280px"></label>
    <label>Dias <input name="dias_retroativos" type="number" min="1" max="365" value="${p.dias_retroativos}"></label>
    <label style="flex-direction:row;align-items:center;gap:6px">
      <input name="ativo" type="checkbox" ${p.ativo ? "checked" : ""} style="width:auto"> Ativo
    </label>
    <button class="acao" type="submit">Salvar</button>
  `;
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const fd = new FormData(form);
    await api(`/portais/${p.id}`, {
      method: "PUT",
      body: JSON.stringify({
        nome: fd.get("nome"),
        url_listagem: fd.get("url_listagem"),
        dias_retroativos: Number(fd.get("dias_retroativos")),
        ativo: fd.get("ativo") === "on",
      }),
    });
    carregarPortais();
  });
  return form;
}

// ---------- Notícias ----------
const TAMANHO_PAGINA_NOTICIAS = 20;
let paginaNoticiasAtual = 1;
let portaisFiltrados = new Set();
let statusPortaisCache = null;
let totalNoticiasAtual = 0;

document.getElementById("btn-apagar-tudo").addEventListener("click", async () => {
  const confirmacao = confirm(
    `Isso vai apagar TODAS as ${totalNoticiasAtual} notícias salvas (banco de dados e arquivos .md).\n\nEssa ação não pode ser desfeita. Confirma?`
  );
  if (!confirmacao) return;
  try {
    const resp = await api("/noticias", { method: "DELETE" });
    alert(`${resp.apagadas} notícias apagadas.`);
    portaisFiltrados.clear();
    paginaNoticiasAtual = 1;
    statusPortaisCache = null;
    carregarChipsPortais();
    carregarNoticias();
  } catch (err) {
    alert(`Erro ao apagar: ${err.message}`);
  }
});

document.getElementById("btn-pagina-anterior").addEventListener("click", () => {
  if (paginaNoticiasAtual > 1) {
    paginaNoticiasAtual -= 1;
    carregarNoticias();
  }
});
document.getElementById("btn-pagina-proxima").addEventListener("click", () => {
  paginaNoticiasAtual += 1;
  carregarNoticias();
});
document.getElementById("ordenar-noticias").addEventListener("change", () => {
  paginaNoticiasAtual = 1;
  carregarNoticias();
});
document.getElementById("agrupar-portal").addEventListener("change", () => {
  paginaNoticiasAtual = 1;
  carregarNoticias();
});
document.getElementById("btn-limpar-filtro-portal").addEventListener("click", () => {
  portaisFiltrados.clear();
  paginaNoticiasAtual = 1;
  carregarChipsPortais();
  carregarNoticias();
});

async function carregarChipsPortais() {
  const container = document.getElementById("chips-portais");
  if (!statusPortaisCache) {
    try {
      statusPortaisCache = await api("/status");
    } catch (err) {
      container.innerHTML = `<p class="muted">Erro ao carregar portais: ${err.message}</p>`;
      return;
    }
  }
  container.innerHTML = "";
  statusPortaisCache.portais
    .filter((p) => p.total_noticias > 0)
    .sort((a, b) => b.total_noticias - a.total_noticias)
    .forEach((p) => {
      const id = String(p.portal_id);
      const marcado = portaisFiltrados.has(id);
      const chip = el("button", { type: "button", class: `chip${marcado ? " selecionado" : ""}` }, [
        document.createTextNode(`${p.nome} `),
        el("strong", { text: p.total_noticias }),
      ]);
      chip.addEventListener("click", () => {
        if (portaisFiltrados.has(id)) portaisFiltrados.delete(id);
        else portaisFiltrados.add(id);
        paginaNoticiasAtual = 1;
        carregarChipsPortais();
        carregarNoticias();
      });
      container.appendChild(chip);
    });
  document.getElementById("btn-limpar-filtro-portal").style.display = portaisFiltrados.size > 0 ? "" : "none";
}

async function carregarNoticias() {
  const lista = document.getElementById("lista-noticias");
  lista.innerHTML = "Carregando...";

  const agrupar = document.getElementById("agrupar-portal").checked;
  const params = new URLSearchParams();
  portaisFiltrados.forEach((id) => params.append("portal_id", id));
  params.set("ordenar", document.getElementById("ordenar-noticias").value);
  params.set("agrupar_portal", agrupar);
  params.set("pagina", paginaNoticiasAtual);
  params.set("tamanho_pagina", TAMANHO_PAGINA_NOTICIAS);

  let resposta;
  try {
    resposta = await api(`/noticias?${params.toString()}`);
  } catch (err) {
    lista.innerHTML = `<p class="muted">Erro ao carregar notícias: ${err.message}</p>`;
    return;
  }

  document.getElementById("total-noticias").textContent = `Total: ${resposta.total} notícias`;
  totalNoticiasAtual = resposta.total;
  document.getElementById("pagina-atual-texto").textContent =
    `Página ${resposta.pagina} de ${resposta.total_paginas}`;
  document.getElementById("btn-pagina-anterior").disabled = resposta.pagina <= 1;
  document.getElementById("btn-pagina-proxima").disabled = resposta.pagina >= resposta.total_paginas;

  lista.innerHTML = "";
  if (resposta.itens.length === 0) {
    lista.innerHTML = '<p class="vazio">Nenhuma notícia encontrada para esse filtro.</p>';
    return;
  }

  let portalAnterior = null;
  resposta.itens.forEach((n) => {
    if (agrupar && n.portal_nome !== portalAnterior) {
      lista.appendChild(el("div", { class: "grupo-portal-header" }, [
        el("span", { class: "grupo-nome", text: n.portal_nome }),
      ]));
      portalAnterior = n.portal_nome;
    }
    const det = el("details", { class: "card" });
    const resumo = agrupar
      ? `${n.titulo || n.url} — ${n.data_publicacao || "data desconhecida"}`
      : `${n.titulo || n.url} — ${n.portal_nome} — ${n.data_publicacao || "data desconhecida"}`;

    const summaryConteudo = el("div", { class: "noticia-summary" });
    if (n.imagem_url) summaryConteudo.appendChild(imagemEl(n.imagem_url, "noticia-thumb"));
    summaryConteudo.appendChild(el("span", { text: resumo }));
    det.appendChild(el("summary", {}, [summaryConteudo]));

    const corpo = el("div", { class: "corpo-noticia" });
    if (n.imagem_url) corpo.appendChild(imagemEl(n.imagem_url, "noticia-imagem-grande"));

    if (n.imagens_extra && n.imagens_extra.length > 0) {
      const galeria = el("div", { class: "galeria-midia" });
      n.imagens_extra.forEach((src) => {
        const link = el("a", { href: src, target: "_blank", rel: "noopener" }, [imagemEl(src, "galeria-thumb")]);
        galeria.appendChild(link);
      });
      corpo.appendChild(el("p", { html: "<strong>Mais imagens:</strong>" }));
      corpo.appendChild(galeria);
    }

    if (n.videos && n.videos.length > 0) {
      const listaVideos = el("div", { class: "lista-videos" });
      n.videos.forEach((src, i) => {
        listaVideos.appendChild(el("a", { href: src, target: "_blank", rel: "noopener", class: "link-video", text: `Vídeo ${i + 1}` }));
      });
      corpo.appendChild(el("p", { html: "<strong>Vídeos:</strong>" }));
      corpo.appendChild(listaVideos);
    }

    corpo.appendChild(el("p", { html: `<strong>URL:</strong> <a href="${n.url}" target="_blank" rel="noopener">${n.url}</a>` }));
    corpo.appendChild(el("p", { html: `<strong>Autor:</strong> ${n.autor || "—"}` }));
    corpo.appendChild(el("p", { html: `<strong>Arquivo:</strong> <span class="codigo">${n.arquivo_path || "—"}</span>` }));
    if (n.resumo) {
      corpo.appendChild(el("div", { class: "resumo-ia" }, [
        el("strong", { text: "Resumo (IA): " }),
        el("span", { text: n.resumo }),
      ]));
    }
    corpo.appendChild(el("p", { text: n.conteudo || "sem conteúdo extraído" }));

    det.appendChild(corpo);
    lista.appendChild(det);
  });
}

// ---------- Status ----------
async function carregarStatus() {
  const metrics = document.getElementById("metrics-status");
  const corpoTabela = document.querySelector("#tabela-status tbody");
  metrics.innerHTML = "Carregando...";
  corpoTabela.innerHTML = "";
  let dados;
  try {
    dados = await api("/status");
  } catch (err) {
    metrics.innerHTML = `<p class="muted">Erro ao carregar status: ${err.message}</p>`;
    return;
  }
  metrics.innerHTML = "";
  [
    ["Portais cadastrados", dados.portais_cadastrados],
    ["Com notícias", dados.portais_com_noticias],
    ["Sem dados", dados.portais_sem_dados],
    ["Total de notícias", dados.total_noticias],
  ].forEach(([rotulo, valor]) => {
    metrics.appendChild(el("div", { class: "metric" }, [
      el("div", { class: "valor", text: valor }),
      el("div", { class: "rotulo", text: rotulo }),
    ]));
  });

  if (dados.portais.length === 0) {
    corpoTabela.appendChild(el("tr", {}, [el("td", { colspan: "8", class: "vazio", text: "Nenhum portal cadastrado ainda." })]));
    return;
  }

  const badge = { ok: "ok", sem_noticias: "sem notícias", sem_mascara: "sem máscara" };
  dados.portais.forEach((p) => {
    const tr = el("tr", { class: p.ativo ? "" : "linha-inativa" });
    tr.appendChild(el("td", { html: `<span class="badge ${p.status}">${badge[p.status] || p.status}</span>` }));
    tr.appendChild(el("td", { html: `<span class="badge ${p.ativo ? "ativo" : "inativo"}">${p.ativo ? "sim" : "desativado"}</span>` }));
    tr.appendChild(el("td", { text: p.nome }));
    tr.appendChild(el("td", { text: p.dias_retroativos }));
    tr.appendChild(el("td", { text: p.total_noticias }));
    tr.appendChild(el("td", { text: p.periodo_coberto || "—" }));
    tr.appendChild(el("td", { text: p.ultima_coleta || "—" }));
    tr.appendChild(el("td", { html: p.link_selector ? `<span class="codigo">${p.link_selector}</span>` : "—" }));
    corpoTabela.appendChild(tr);
  });
}

async function reconectarJobAtivo() {
  // Um job continua rodando no backend mesmo se a página for recarregada
  // (o acompanhamento visual é que se perde). Ao abrir a página, reconecta
  // automaticamente na barra geral se houver algo em andamento.
  let listaJobs;
  try {
    listaJobs = await api("/jobs?limite=20");
  } catch {
    return;
  }
  const ativo = listaJobs.find((j) => j.status === "running" || j.status === "pending");
  if (ativo) {
    acompanharJob(ativo.id, document.getElementById("log-geral"), barraProgressoGeral, () => carregarPortais());
  }
}

carregarPortais();
reconectarJobAtivo();

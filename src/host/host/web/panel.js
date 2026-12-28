// El panel de la sesión. Recibe todo por /api/vivo y pide las operaciones por POST (host/panel.py).
// Lo que viene de la base o de los equipos se escribe siempre con textContent.

const $ = (selector, raiz = document) => raiz.querySelector(selector);
const $$ = (selector, raiz = document) => [...raiz.querySelectorAll(selector)];
const num = (x, decimales = 0) =>
  x.toLocaleString("es-AR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
const lista = (cosas) => cosas.filter(Boolean).join(" · ");

const EQUIPOS = { insole_left: "Plantilla izquierda", insole_right: "Plantilla derecha", waist: "Cintura" };
const PIES = { left: "Izquierdo", right: "Derecho" };
const MODOS = { exploratory: "exploratoria", operational: "operativa", edge: "edge" };
const LUGARES = { lab: "laboratorio", clinic: "clínica", home: "casa" };
const MARCAS = { baja_confianza: "baja confianza", no_crossover: "sin cruce de carga" };
const MOTIVOS = {
  normal: "la cerró el operador",
  link_lost: "se cortó el Bluetooth",
  insole_lost: "se perdió una plantilla",
  reboot: "se reinició un equipo",
  unclean: "el programa se cerró en plena sesión",
};

let estado = null;
let pacientes = [];

// --- lo que manda el host ------------------------------------------------------------------------

const canal = new EventSource("api/vivo");
let sinHost = false;
canal.onopen = () => { sinHost = false; };
canal.onerror = () => { sinHost = true; avisar(); };
canal.addEventListener("estado", (e) => { estado = JSON.parse(e.data); pintar(); });
canal.addEventListener("datos", (e) => recibir(JSON.parse(e.data)));

// --- lo que se le pide ---------------------------------------------------------------------------

async function pedir(ruta, cuerpo) {
  const opciones = cuerpo === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
  };
  const respuesta = await fetch(`api/${ruta}`, opciones).catch(() => {
    throw new Error("El host no responde: ¿se cerró el programa?");
  });
  if (respuesta.status === 204) return null;
  const datos = await respuesta.json().catch(() => ({}));
  if (respuesta.ok) return datos;
  if (typeof datos.detail === "string") throw new Error(datos.detail[0].toUpperCase() + datos.detail.slice(1));
  throw new Error("El host no entendió el pedido.");
}

/** Hace un pedido desde un botón y muestra al lado por qué no se pudo. */
async function desde(boton, hacer) {
  const error = $(".error", boton.closest("form, .cuerpo"));
  if (error) error.textContent = "";
  boton.disabled = true;
  try {
    await hacer();
  } catch (e) {
    if (error) error.textContent = e.message;
  } finally {
    boton.disabled = false;
  }
}

const alEnviar = (form, hacer) => form.addEventListener("submit", (e) => {
  e.preventDefault();
  desde(e.submitter, () => hacer(Object.fromEntries(new FormData(form))));
});
const alApretar = (selector, hacer) => $$(selector).forEach((b) => b.addEventListener("click", () => desde(b, () => hacer(b))));

alEnviar($("#form-entrar"), (d) => pedir("entrar", d));

const formConectar = $("#form-conectar");
alEnviar(formConectar, (d) => pedir("conectar", {
  fuente: d.fuente, duracion_s: +d.duracion_s, perdidas: d.perdidas / 100, sin_cruce: d.sin_cruce || null,
  velocidad: +d.velocidad, grabacion: d.grabacion ?? "",
}));
formConectar.fuente.addEventListener("change", elegirFuente);
alApretar("#desconectar", () => pedir("desconectar", {}));

alEnviar($("#form-preparar"), async (d) => {
  await pedir("preparar", d);
  delete $("[data-paso='2']").dataset.abierto;
});
const formPaciente = $("#form-paciente");
$("#abrir-paciente").addEventListener("click", () => { formPaciente.hidden = false; formPaciente.codigo.focus(); });
$("#cancelar-paciente").addEventListener("click", () => { formPaciente.hidden = true; });
alEnviar(formPaciente, async (d) => {
  const { id } = await pedir("pacientes", {
    codigo: d.codigo, cohorte: d.condicion === "healthy" ? "healthy" : "affected",
    lado: d.condicion === "healthy" ? null : d.condicion, nacimiento: d.nacimiento ? +d.nacimiento : null,
  });
  await traerPacientes(id);
  formPaciente.reset();
  formPaciente.hidden = true;
});

alApretar("[data-pose]", (b) => pedir("calibrar", { pose: b.dataset.pose }));
alApretar("#iniciar", () => pedir("iniciar", {}));
alApretar("#cerrar", () => pedir("cerrar", {}));
alApretar("#reintentar", () => pedir("reintentar", {}));
$$("[data-abrir]").forEach((b) => b.addEventListener("click", () => {
  const paso = b.closest("li");
  if ("abierto" in paso.dataset) delete paso.dataset.abierto; else paso.dataset.abierto = "";
}));

async function traerPacientes(elegido) {
  pacientes = await pedir("pacientes");
  const opciones = pacientes.map((p) => new Option(lista([p.external_code, condicion(p)]), p.id));
  const select = $("#form-preparar").paciente;
  elegido ??= select.value || estado?.paciente?.id;
  select.replaceChildren(new Option("Elegir…", ""), ...opciones);
  select.value = pacientes.some((p) => p.id === elegido) ? elegido : "";
}

const condicion = (p) => p.cohort === "healthy" ? "sano" : `afectado, lado ${PIES[p.affected_side].toLowerCase()}`;

async function elegirFuente() {
  const fuente = formConectar.fuente.value;
  $$("[data-fuente]").forEach((g) => { g.hidden = !g.dataset.fuente.split(" ").includes(fuente); });
  if (fuente === "grabacion") {
    const sesiones = await pedir("grabaciones");
    formConectar.grabacion.replaceChildren(...sesiones.map((s) => {
      const quien = pacientes.find((p) => p.id === s.paciente)?.external_code;
      const fecha = new Date(s.fecha * 1000).toLocaleString("es-AR", { dateStyle: "short", timeStyle: "short", hour12: false });
      return new Option(lista([fecha, quien]), s.id);
    }));
  }
}

// --- el estado -----------------------------------------------------------------------------------

const PASO_DE_FASE = [1, 1, 2, 3, 5, 5, 6, 7, 8];
let usuarioAnterior;

function pintar() {
  const e = estado;
  if (e.usuario !== usuarioAnterior) {
    usuarioAnterior = e.usuario;
    if (e.usuario) {
      traerPacientes().catch(() => {});
      formConectar.fuente.value = e.base_local ? "sintetica" : "ble";
      for (const o of formConectar.fuente.options) o.disabled = o.value !== "ble" && !e.base_local;
      elegirFuente();
    }
  }
  $("#base").textContent = e.usuario ? lista([e.base_local ? "Base local" : "Base remota", e.usuario]) : "Sin base";
  pintarCola(e.cola, Boolean(e.sesion));
  pintarEntrada(e);
  pintarPasos(e);
  pintarCifras(e);
  pintarEquipos();
  avisar();
}

function pintarCola({ pendientes, apartadas, problema, errores }, grabando) {
  let como = "bien", texto = "Todo guardado en la base";
  if (apartadas) [como, texto] = ["mal", `La base rechazó ${apartadas} ${apartadas === 1 ? "operación" : "operaciones"}`];
  else if (problema) [como, texto] = ["atencion", `${problema[0].toUpperCase()}${problema.slice(1)}: ${pendientes} en espera, no se pierde nada`];
  else if (grabando) texto = "Guardando en la base";
  else if (pendientes) texto = "Guardando lo último…";
  $("#cola .punto").dataset.como = como;
  $("#cola-texto").textContent = texto;
  $("#cola").toggleAttribute("data-abre", apartadas > 0);
  $("#cola-errores").replaceChildren(...errores.map((x) => elemento("li", x)));
}

function pintarEntrada(e) {
  $("#form-entrar").hidden = Boolean(e.usuario);
  $("#entrar-campos").hidden = e.usuario_configurado;
  $("#entrar-motivo").textContent = e.sin_base;
  $("#form-entrar button").textContent = e.usuario_configurado ? "Volver a intentar" : "Entrar";
}

function pintarPasos(e) {
  const actual = PASO_DE_FASE[e.fase];
  for (const li of $$("li[data-paso]")) {
    const n = +li.dataset.paso;
    const antes = li.dataset.estado;
    li.dataset.estado = !e.usuario || n > actual ? "pendiente" : n < actual ? "hecho" : "actual";
    if (n === 4 && e.fuente) li.dataset.estado = "informativo"; // corre en paralelo con los demás
    if (n === 8 && e.ultima) li.dataset.estado = "hecho";
    if (antes !== li.dataset.estado) delete li.dataset.abierto;
    if (n === actual) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  }
  const resumen = (n, texto) => { $(`[data-paso="${n}"] .resumen`).textContent = texto; };
  const faltan = Object.keys(EQUIPOS).filter((rol) => rol !== "waist" && !e.equipos[rol]?.enlazado);
  resumen(1, e.fuente ? lista([
    e.fuente[0].toUpperCase() + e.fuente.slice(1),
    faltan.length ? `falta: ${faltan.map((r) => EQUIPOS[r].toLowerCase()).join(" y ")}` : "los tres equipos conectados",
  ]) : e.fase === 1 ? "Conectando…" : "");
  $("#desconectar").hidden = ![2, 5, 6].includes(e.fase);

  resumen(2, actual > 2 && e.paciente ? lista([
    e.paciente.external_code, condicion(e.paciente), MODOS[e.modo], LUGARES[e.entorno]]) : "");
  resumen(3, actual > 3 ? "Set de features cargado. Una captura no lleva modelo." : e.fase === 3 ? "Preparando…" : "");

  const temperaturas = Object.keys(EQUIPOS).map((rol) => e.fuente && e.equipos[rol]?.temperatura_c).filter((t) => t != null);
  resumen(4, temperaturas.length
    ? `${temperaturas.map((t) => num(t, 1)).join(" · ")} °C\nPor ahora sólo se muestra: no frena el arranque.` : "");

  resumen(5, e.calibracion ? Object.entries(e.calibracion).map(([pie, c]) =>
    `${PIES[pie]}: apoya desde ${num(c.f_on / 10)} y despega bajo ${num(c.f_off / 10)} cuentas`).join("\n") : "");
  $$("[data-pose]").forEach((b) => { b.textContent = e.poses.includes(b.dataset.pose) ? "Medir de nuevo" : "Medir"; });
  $("[data-paso='2'] [data-abrir]").hidden = $("[data-paso='5'] [data-abrir]").hidden = e.fase !== 6;
  if (e.fase === 5) $("[data-paso='2'] [data-abrir]").hidden = false;

  $("#verificacion").replaceChildren(...e.verificacion.map(({ que, bien }) => {
    const li = elemento("li", que);
    li.toggleAttribute("data-falta", !bien);
    return li;
  }));
  $("#iniciar").disabled = e.ocupado || e.verificacion.some((v) => !v.bien);

  resumen(7, e.sesion ? `Grabando desde las ${hora(e.sesion.inicio)}` : "");
  const u = e.ultima;
  resumen(8, lista([
    u && `Última sesión: ${duracion(u.segundos)}, ${MOTIVOS[u.motivo]}`,
    e.sucias && `Al arrancar se ${e.sucias === 1 ? "cerró 1 sesión que había" : `cerraron ${e.sucias} sesiones que habían`} quedado sin cerrar`,
  ]));
}

function pintarCifras(e) {
  const s = e.sesion ?? e.ultima;
  $("#c-tiempo").textContent = s ? duracion(s.segundos) : "—";
  $("#c-left").textContent = s ? num(s.zancadas.left) : "—";
  $("#c-right").textContent = s ? num(s.zancadas.right) : "—";
  const suma = (o) => Object.values(o).reduce((a, b) => a + b, 0);
  const [llegaron, perdidas] = s ? [suma(s.muestras), suma(s.perdidas)] : [0, 0];
  $("#c-perdidas").textContent = llegaron ? `${num(100 * perdidas / (llegaron + perdidas), 1)} %` : "—";
  $("#recta").textContent = s
    ? `Hora: ${s.recta.pares} intercambios con la cintura, residuo ${num(s.recta.rmse_us / 1000, 1)} ms, deriva ${num(s.recta.deriva_ppm, 1)} ppm.` : "";
}

const vistos = {}; // cuándo cambió por última vez lo que informa cada equipo
function pintarEquipos() {
  const ahora = performance.now();
  $("#equipos").replaceChildren(...Object.entries(EQUIPOS).map(([rol, nombre]) => {
    const d = estado.equipos[rol];
    const fila = elemento("tr");
    if (!d || d.uptime_s === undefined || !estado.fuente) {
      fila.append(elemento("td", nombre), ...Array.from({ length: 6 }, () => elemento("td", "—")));
      return fila;
    }
    const huella = `${d.uptime_s} ${d.temperatura_c}`;
    if (vistos[rol]?.huella !== huella) vistos[rol] = { huella, cuando: ahora };
    const callado = Math.floor((ahora - vistos[rol].cuando) / 1000);
    const [como, texto] = !(d.enlazado || rol === "waist") ? ["mal", "Sin conexión"]
      : callado > 4 ? ["atencion", `Callada hace ${callado} s`] : ["bien", "Conectada"];
    const enlace = elemento("td");
    const punto = elemento("span");
    punto.className = "punto";
    punto.dataset.como = como;
    const marca = elemento("span");
    marca.className = "enlace-equipo";
    marca.append(punto, texto);
    enlace.append(marca);
    fila.append(elemento("td", nombre), enlace,
      elemento("td", `${num(d.bateria_mv / 1000, 2)} V`), elemento("td", `${num(d.temperatura_c, 1)} °C`),
      elemento("td", duracion(d.uptime_s)), elemento("td", num(d.perdidas)),
      elemento("td", rol === "waist" ? "Referencia" : `± ${num(d.sync_us)} µs`));
    return fila;
  }));
}

/** Lo que el operador tiene que saber ya: que lo que está mirando no es lo que está pasando. */
function avisar() {
  let texto = "";
  const u = estado?.ultima;
  const callado = Math.floor((performance.now() - ultimaLlegada) / 1000);
  if (sinHost) texto = "Se perdió la conexión con el host. Lo que se ve quedó detenido; si el programa se cerró, hay que volver a abrirlo.";
  else if (estado?.sesion?.problema) texto = `Atención: ${estado.sesion.problema}`;
  else if (estado?.fase === 7 && callado >= 3) texto = `Hace ${callado} s que no llegan muestras de la cintura.`;
  else if (u && u.motivo !== "normal" && estado.fase < 5) texto = `La sesión se cerró sola a los ${duracion(u.segundos)}: ${
    MOTIVOS[u.motivo]}. Lo que se grabó hasta ahí está guardado; para seguir hay que abrir otra.`;
  $("#aviso").hidden = !texto;
  if ($("#aviso").textContent !== texto) $("#aviso").textContent = texto;
}
setInterval(() => { avisar(); if (estado) pintarEquipos(); }, 1000);

function elemento(tipo, texto) {
  const e = document.createElement(tipo);
  if (texto !== undefined) e.textContent = texto;
  return e;
}
const dosCifras = (x) => String(x).padStart(2, "0");
function duracion(segundos) {
  const s = Math.max(0, Math.round(segundos)), h = Math.floor(s / 3600);
  return `${h ? `${h}:` : ""}${dosCifras(Math.floor(s / 60) % 60)}:${dosCifras(s % 60)}`;
}
const hora = (iso) => new Date(iso).toLocaleTimeString("es-AR", { hour12: false });

// --- las señales ---------------------------------------------------------------------------------

const VENTANA = 8000; // ms que se ven
const HUECO = 25; // sin dos muestras seguidas, la línea se corta: lo que falta se ve
const MARGEN = { izq: 46, der: 10 };
const ALTO = { etiquetas: 18, fsr: 120, separacion: 20, acel: 50, eje: 20 };
const TOPES_ACEL = [1, 2, 4, 8, 16];

const graficos = $$("#graficos figure").map((figura) => ({ rol: figura.dataset.rol, lienzo: $("canvas", figura) }));
let senales, eventos;
let borde, ultimoT; // t de la derecha del gráfico y de la última muestra
let ultimaLlegada = performance.now();
let congelado = false;
let cursor = null; // fracción de la ventana, de 0 a 1

function vaciar() {
  senales = Object.fromEntries(Object.keys(EQUIPOS).map((rol) => [rol, { t: [], acel: [], punta: [], talon: [] }]));
  eventos = [];
  borde = ultimoT = 0;
}
vaciar();

function recibir({ equipos, eventos: nuevos }) {
  for (const [rol, d] of Object.entries(equipos)) {
    if (d.t[0] < senales[rol].t.at(-1) - 1000) vaciar(); // otra conexión: la cuenta volvió a empezar
    const s = senales[rol];
    for (const [columna, valores] of Object.entries(d)) s[columna].push(...valores);
    if (!borde) borde = d.t[0];
    ultimoT = Math.max(ultimoT, d.t.at(-1));
    ultimaLlegada = performance.now();
  }
  eventos.push(...nuevos);
  if (!congelado) {
    for (const s of Object.values(senales)) {
      const sobran = indice(s.t, ultimoT - 3 * VENTANA);
      if (sobran > 500) for (const columna of Object.values(s)) columna.splice(0, sobran);
    }
    eventos = eventos.slice(-200);
  }
  if (nuevos.length) pintarEventos();
  $("#vacio").hidden = true;
}

function pintarEventos() {
  $("#eventos").replaceChildren(...eventos.slice(-6).reverse().map((e) => {
    const fila = elemento("tr");
    fila.append(elemento("td", hora(e.hora)), elemento("td", PIES[e.pie]), elemento("td", e.tipo), elemento("td", num(e.zancada)),
      elemento("td", e.confianza == null ? "—" : num(e.confianza, 2)),
      elemento("td", e.marcas.map((m) => MARCAS[m] ?? m).join(", ") || "—"));
    return fila;
  }));
}

/** El primer índice con t >= buscado. */
function indice(t, buscado) {
  let a = 0, b = t.length;
  while (a < b) {
    const medio = (a + b) >> 1;
    if (t[medio] < buscado) a = medio + 1; else b = medio;
  }
  return a;
}

let colores;
function leerColores() {
  const estilo = getComputedStyle(document.documentElement);
  colores = Object.fromEntries(["punta", "talon", "acel", "tinta", "tinta-2", "grilla", "eje", "superficie"]
    .map((c) => [c, estilo.getPropertyValue(`--${c}`).trim()]));
}
leerColores();
matchMedia("(prefers-color-scheme: dark)").addEventListener("change", leerColores);

/** Un solo tope para los tres equipos: si no, no se podrían comparar. */
function topeAceleracion() {
  let maximo = 0;
  for (const s of Object.values(senales)) {
    const hasta = indice(s.t, borde + 1);
    for (let i = indice(s.t, borde - VENTANA); i < hasta; i++) maximo = Math.max(maximo, s.acel[i] ?? 0);
  }
  return TOPES_ACEL.find((t) => t >= maximo) ?? TOPES_ACEL.at(-1);
}

function dibujar({ rol, lienzo }, tope) {
  const conFsr = rol !== "waist", conEje = rol === "waist";
  const alto = (conFsr ? ALTO.etiquetas + ALTO.fsr + ALTO.separacion : 6) + ALTO.acel + (conEje ? ALTO.eje : 6);
  const ancho = lienzo.clientWidth, escala = devicePixelRatio;
  if (lienzo.width !== Math.round(ancho * escala) || lienzo.height !== Math.round(alto * escala)) {
    lienzo.width = Math.round(ancho * escala);
    lienzo.height = Math.round(alto * escala);
    lienzo.style.height = `${alto}px`;
  }
  const ctx = lienzo.getContext("2d");
  ctx.setTransform(escala, 0, 0, escala, 0, 0);
  ctx.clearRect(0, 0, ancho, alto);
  ctx.font = "11px system-ui, sans-serif";

  const derecha = ancho - MARGEN.der, inicio = borde - VENTANA;
  const x = (t) => MARGEN.izq + ((t - inicio) / VENTANA) * (derecha - MARGEN.izq);
  const s = senales[rol];
  const desde = Math.max(0, indice(s.t, inicio) - 1), hasta = indice(s.t, borde + 1);

  const linea = (x1, y1, x2, y2, color) => {
    ctx.beginPath();
    ctx.moveTo(Math.round(x1) + 0.5, Math.round(y1) + 0.5);
    ctx.lineTo(Math.round(x2) + 0.5, Math.round(y2) + 0.5);
    ctx.strokeStyle = color;
    ctx.lineWidth = 1;
    ctx.stroke();
  };
  const panel = (arriba, altura, tope, marcas, textos, dibujarSeries) => {
    const y = (v) => arriba + altura - (Math.min(v, tope) / tope) * altura;
    for (let seg = 2; seg < VENTANA / 1000; seg += 2) linea(x(inicio + seg * 1000), arriba, x(inicio + seg * 1000), arriba + altura, colores.grilla);
    ctx.fillStyle = colores["tinta-2"];
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    marcas.forEach((m, i) => {
      linea(MARGEN.izq, y(m), derecha, y(m), m ? colores.grilla : colores.eje);
      ctx.fillText(textos[i], MARGEN.izq - 8, y(m));
    });
    ctx.save();
    ctx.beginPath();
    ctx.rect(MARGEN.izq, arriba - 2, derecha - MARGEN.izq, altura + 4);
    ctx.clip();
    dibujarSeries(y);
    ctx.restore();
  };
  const serie = (valores, y, color) => {
    ctx.beginPath();
    let anterior = -Infinity;
    for (let i = desde; i < hasta; i++) {
      if (valores[i] == null) { anterior = -Infinity; continue; }
      if (s.t[i] - anterior > HUECO) ctx.moveTo(x(s.t[i]), y(valores[i])); else ctx.lineTo(x(s.t[i]), y(valores[i]));
      anterior = s.t[i];
    }
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.lineJoin = ctx.lineCap = "round";
    ctx.stroke();
  };

  let arriba = 6;
  if (conFsr) {
    const pie = rol === "insole_left" ? "left" : "right";
    arriba = ALTO.etiquetas;
    ctx.textBaseline = "alphabetic";
    for (const e of eventos) {
      if (e.pie !== pie || e.t < inicio || e.t > borde) continue;
      linea(x(e.t), arriba, x(e.t), arriba + ALTO.fsr, colores.eje);
      ctx.fillStyle = colores["tinta-2"];
      ctx.textAlign = "center";
      ctx.fillText(e.tipo + (e.marcas.length ? "*" : ""), x(e.t), arriba - 6);
    }
    panel(arriba, ALTO.fsr, 4095, [0, 2000, 4000], ["0", "2.000", "4.000"], (y) => {
      serie(s.punta, y, colores.punta);
      serie(s.talon, y, colores.talon);
    });
    arriba += ALTO.fsr + ALTO.separacion;
  }
  panel(arriba, ALTO.acel, tope, [0, tope], ["0", `${tope} g`], (y) => serie(s.acel, y, colores.acel));

  if (conEje) {
    const llegando = !ultimoT || (estado?.sesion && !sinHost);
    ctx.fillStyle = colores["tinta-2"];
    ctx.textBaseline = "alphabetic";
    for (let seg = 0; seg <= VENTANA / 1000; seg += 2) {
      const falta = VENTANA / 1000 - seg;
      ctx.textAlign = seg === 0 ? "left" : falta ? "center" : "right";
      ctx.fillText(falta ? `−${falta} s` : congelado ? "congelado" : llegando ? "ahora" : "último dato", x(inicio + seg * 1000), arriba + ALTO.acel + 15);
    }
  }
  if (cursor !== null) linea(x(inicio + cursor * VENTANA), 0, x(inicio + cursor * VENTANA), arriba + ALTO.acel, colores["tinta-2"]);
}

let cuadroAnterior = performance.now();
const conCalma = matchMedia("(prefers-reduced-motion: reduce)");
function cuadro(ahora) {
  requestAnimationFrame(cuadro);
  if (conCalma.matches && ahora - cuadroAnterior < 500) return;
  // Los datos llegan de a tandas; el borde los sigue suavizado para que el trazo no avance a saltos.
  if (!congelado) borde += (ultimoT - borde) * (1 - Math.exp((cuadroAnterior - ahora) / 200));
  cuadroAnterior = ahora;
  const tope = topeAceleracion();
  graficos.forEach((g) => dibujar(g, tope));
  pintarGlobo();
}
requestAnimationFrame(cuadro);

// --- mirar un instante ---------------------------------------------------------------------------

const zona = $("#graficos"), globo = $("#globo");
let posicion = null;

$("#congelar").addEventListener("click", (e) => {
  congelado = !congelado;
  e.target.setAttribute("aria-pressed", congelado);
  e.target.textContent = congelado ? "Seguir en vivo" : "Congelar";
});

const fraccion = (px) => {
  const r = graficos[0].lienzo.getBoundingClientRect();
  return Math.min(1, Math.max(0, (px - r.left - MARGEN.izq) / (r.width - MARGEN.izq - MARGEN.der)));
};
for (const { lienzo } of graficos) {
  lienzo.addEventListener("pointermove", (e) => {
    cursor = fraccion(e.clientX);
    posicion = { x: e.clientX - zona.getBoundingClientRect().left, y: e.clientY - zona.getBoundingClientRect().top };
  });
  lienzo.addEventListener("pointerleave", () => { cursor = null; });
}
zona.addEventListener("keydown", (e) => {
  const paso = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
  if (e.key === "Escape") cursor = null;
  if (!paso) return;
  e.preventDefault();
  cursor = Math.min(1, Math.max(0, (cursor ?? 1) + (paso * (e.shiftKey ? 200 : 20)) / VENTANA));
  const lienzo = graficos[0].lienzo;
  posicion = { x: lienzo.offsetLeft + MARGEN.izq + cursor * (lienzo.clientWidth - MARGEN.izq - MARGEN.der), y: 60 };
});
zona.addEventListener("blur", () => { cursor = null; });

function pintarGlobo() {
  globo.hidden = cursor === null || !ultimoT;
  if (globo.hidden) return;
  const t = borde - VENTANA + cursor * VENTANA;
  const valor = (rol, columna, decimales) => {
    const s = senales[rol], i = indice(s.t, t - 5);
    return Math.abs(s.t[i] - t) <= 10 && s[columna][i] != null ? num(s[columna][i], decimales) : "—";
  };
  const filas = [
    ["", "Izq.", "Der.", "Cintura"],
    ["Punta", valor("insole_left", "punta"), valor("insole_right", "punta"), ""],
    ["Talón", valor("insole_left", "talon"), valor("insole_right", "talon"), ""],
    ["Aceleración (g)", ...Object.keys(EQUIPOS).map((rol) => valor(rol, "acel", 2))],
  ];
  const tabla = elemento("table");
  const claves = [null, "punta", "talon", "acel"];
  filas.forEach((celdas, i) => {
    const fila = elemento("tr");
    celdas.forEach((c, j) => {
      const celda = elemento(i === 0 || j === 0 ? "th" : "td", j ? c : undefined);
      if (j) celda.className = "num";
      else if (claves[i]) {
        const clave = elemento("span", c);
        clave.className = `clave ${claves[i]}`;
        celda.append(clave);
      }
      fila.append(celda);
    });
    tabla.append(fila);
  });
  const cerca = eventos.filter((e) => Math.abs(e.t - t) <= 60).map((e) => elemento("p",
    lista([`${e.tipo} ${PIES[e.pie].toLowerCase()}`, `zancada ${num(e.zancada)}`, ...e.marcas.map((m) => MARCAS[m] ?? m)])));
  globo.replaceChildren(elemento("p", `−${num((borde - t) / 1000, 2)} s`), tabla, ...cerca);
  const ancho = globo.offsetWidth;
  const x = posicion.x + 16 + ancho > zona.clientWidth ? posicion.x - ancho - 16 : posicion.x + 16;
  globo.style.transform = `translate(${Math.max(0, x)}px, ${Math.max(0, posicion.y - 20)}px)`;
}

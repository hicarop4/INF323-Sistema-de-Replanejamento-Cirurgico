// Campos do período (início/fim): máscara dd/mm/aaaa hh:mm e calendário próprio em português.
(() => {
  const MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
    "agosto", "setembro", "outubro", "novembro", "dezembro"];
  const SEMANA = ["D", "S", "T", "Q", "Q", "S", "S"];
  const dois = (n) => String(n).padStart(2, "0");

  // "dd/mm/aaaa hh:mm" -> Date (ou null se o texto não for uma data que existe, como 31/02).
  const ler = (texto) => {
    const m = texto.match(/^(\d{2})\/(\d{2})\/(\d{4}) (\d{2}):(\d{2})$/);
    const data = m && new Date(m[3], m[2] - 1, m[1], m[4], m[5]);
    return data && data.getDate() === Number(m[1]) && data.getMonth() === m[2] - 1 ? data : null;
  };
  const escrever = (d) =>
    `${dois(d.getDate())}/${dois(d.getMonth() + 1)}/${d.getFullYear()} ${dois(d.getHours())}:${dois(d.getMinutes())}`;
  const formatar = (d) =>
    [d.slice(0, 2), d.slice(2, 4), d.slice(4, 8)].filter(Boolean).join("/") +
    (d.length > 8 ? " " + [d.slice(8, 10), d.slice(10, 12)].filter(Boolean).join(":") : "");

  // Máscara: o cursor fica onde estava; com o campo cheio, o dígito novo substitui o seguinte.
  const mascarar = (campo) => {
    const antes = campo.value.slice(0, campo.selectionStart).replace(/\D/g, "").length;
    let digitos = campo.value.replace(/\D/g, "");
    const sobra = digitos.length - 12;
    if (sobra > 0) digitos = digitos.slice(0, antes) + digitos.slice(antes + sobra);
    campo.value = formatar(digitos.slice(0, 12));
    let pos = 0;
    for (let n = 0; pos < campo.value.length && n < antes; pos++) if (/\d/.test(campo.value[pos])) n++;
    campo.setSelectionRange(pos, pos);
  };

  let aberto = null; // { grupo, popup, botao }
  const fechar = (devolverFoco) => {
    if (!aberto) return;
    aberto.popup.remove();
    aberto.botao.setAttribute("aria-expanded", "false");
    if (devolverFoco) aberto.botao.focus();
    aberto = null;
  };

  const abrir = (grupo, campo, botao) => {
    fechar();
    const inicial = ler(campo.value) || new Date();
    const mes = new Date(inicial.getFullYear(), inicial.getMonth(), 1);
    const popup = document.createElement("div");
    popup.className = "calendario-popup";
    popup.setAttribute("role", "dialog");
    popup.setAttribute("aria-label", "Escolher data e horário");

    const escolhida = () => ler(campo.value) || inicial;
    const horario = () => [popup.querySelector("[data-hora]").value, popup.querySelector("[data-minuto]").value];
    // Hora de 1 em 1 e minuto de 5 em 5; um minuto quebrado (ex.: 41) marca o múltiplo de 5 abaixo (40).
    const opcoes = (total, passo, atual) =>
      Array.from({ length: total / passo }, (_, i) => i * passo)
        .map((v) => `<option${v === atual - (atual % passo) ? " selected" : ""}>${dois(v)}</option>`).join("");

    const desenhar = () => {
      const sel = escolhida(), hoje = new Date();
      const total = new Date(mes.getFullYear(), mes.getMonth() + 1, 0).getDate();
      let dias = "<span></span>".repeat(mes.getDay());
      for (let dia = 1; dia <= total; dia++) {
        const data = new Date(mes.getFullYear(), mes.getMonth(), dia).toDateString();
        const classes = [data === sel.toDateString() && "escolhido", data === hoje.toDateString() && "hoje"];
        dias += `<button type="button" class="${classes.filter(Boolean).join(" ")}" data-dia="${dia}">${dia}</button>`;
      }
      popup.innerHTML = `
        <div class="cal-topo">
          <button type="button" data-mover="-1" aria-label="Mês anterior">‹</button>
          <strong>${MESES[mes.getMonth()]} de ${mes.getFullYear()}</strong>
          <button type="button" data-mover="1" aria-label="Próximo mês">›</button>
        </div>
        <div class="cal-dias">${SEMANA.map((d) => `<abbr>${d}</abbr>`).join("")}${dias}</div>
        <div class="cal-rodape">
          <span>Horário</span>
          <select data-hora aria-label="Hora">${opcoes(24, 1, sel.getHours())}</select>
          <span>:</span>
          <select data-minuto aria-label="Minuto">${opcoes(60, 5, sel.getMinutes())}</select>
          <button type="button" class="primario" data-pronto>Pronto</button>
        </div>`;
    };

    popup.addEventListener("click", (evento) => {
      const alvo = evento.target.closest("button");
      if (!alvo) return;
      if (alvo.dataset.mover) {
        mes.setMonth(mes.getMonth() + Number(alvo.dataset.mover));
        desenhar();
      } else if (alvo.dataset.dia) {
        campo.value = escrever(new Date(mes.getFullYear(), mes.getMonth(), alvo.dataset.dia, ...horario()));
        desenhar();
      } else if ("pronto" in alvo.dataset) {
        fechar(true);
      }
    });
    popup.addEventListener("change", () => {
      const d = escolhida();
      campo.value = escrever(new Date(d.getFullYear(), d.getMonth(), d.getDate(), ...horario()));
    });

    desenhar();
    grupo.append(popup);
    // Sem espaço embaixo (o formulário fica no fim da página): abre para cima, para o horário não sumir.
    const caixa = popup.getBoundingClientRect();
    if (caixa.bottom > innerHeight && grupo.getBoundingClientRect().top > caixa.height) popup.classList.add("acima");
    popup.scrollIntoView({ block: "nearest" });
    botao.setAttribute("aria-expanded", "true");
    aberto = { grupo, popup, botao };
  };

  document.querySelectorAll(".com-calendario").forEach((grupo) => {
    const campo = grupo.querySelector("input");
    const botao = grupo.querySelector(".calendario");
    campo.addEventListener("input", () => mascarar(campo));
    botao.addEventListener("click", () => (aberto?.grupo === grupo ? fechar() : abrir(grupo, campo, botao)));
  });
  document.addEventListener("pointerdown", (evento) => {
    if (aberto && !aberto.grupo.contains(evento.target)) fechar();
  });
  document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") fechar(true);
  });
})();

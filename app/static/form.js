// Karakter sayacı ve kaydetmeden planlama kontrolü.
const form = document.getElementById("form");
const result = document.getElementById("result");
const count = document.getElementById("count");
let timer;
let latest = 0;

function show(className, lines) {
  const list = document.createElement("ul");
  list.className = className;
  for (const line of lines) {
    const item = document.createElement("li");
    item.textContent = line;
    list.append(item);
  }
  result.replaceChildren(list);
}

async function check() {
  const turn = ++latest;
  const data = Object.fromEntries(new FormData(form));
  try {
    const reply = await fetch("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        platform: data.platform, text: data.text, media_url: data.media_url,
        publish_at: data.publish_at || null, content_id: Number(form.dataset.id) || null,
      }),
    });
    if (!reply.ok) throw new Error(String(reply.status));
    const answer = await reply.json();
    if (turn !== latest) return; // daha yeni bir kontrol yolda
    show(answer.ready ? "good" : "todo", answer.ready ? ["Hazır, planlanabilir."] : answer.problems);
  } catch {
    if (turn === latest) show("todo", ["Kontrol yapılamadı, bağlantıyı deneyin."]);
  }
}

function update() {
  const limit = Number(form.platform.selectedOptions[0].dataset.limit);
  const used = [...form.text.value].length;
  count.textContent = `${used} / ${limit} karakter`;
  count.classList.toggle("over", used > limit);
  clearTimeout(timer);
  timer = setTimeout(check, 350);
}

form.addEventListener("input", update);
update();

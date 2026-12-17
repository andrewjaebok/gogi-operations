(() => {
  const pick = document.getElementById("hq-choice"),
    label = document.getElementById("sol-brief"),
    open = document.getElementById("sol-pair-open");
  const box = document.createElement("dialog");
  box.style.cssText =
    "width:min(430px,92vw);max-height:90dvh;overflow:auto;padding:24px;color:#1c2431;background:#fff;border:1px solid #ccd4df;border-radius:16px;line-height:1.55";
  box.innerHTML =
    '<form><h2>Connect SOL Pulse</h2><p>On the Windows PC, open <code>C:\\SOLPulse\\pairing.txt</code>. Paste its contents below. A new station replaces the previous link for this account.</p><label>Private pairing code<input style="width:100%;margin:8px 0;padding:10px" type="password" autocomplete="off" required></label><p role="status"></p><button type="submit">Connect</button> <button type="button">Close</button></form>';
  document.body.append(box);
  const field = box.querySelector("input"),
    note = box.querySelector("[role=status]"),
    submit = box.querySelector("[type=submit]");
  box.querySelector("[type=button]").onclick = () => box.close();
  box.onclose = () => (field.value = "");
  open.onclick = () => {
    note.textContent = "";
    box.showModal();
  };
  const hash = async (s) =>
    Array.from(
      new Uint8Array(
        await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)),
      ),
      (x) => x.toString(16).padStart(2, "0"),
    ).join("");
  async function check() {
    if (pick.hidden || document.hidden) return;
    try {
      const k = localStorage.getItem("sp-read");
      if (!k) {
        label.textContent = "Workstation · Not linked here";
        return;
      }
      const data = await request("/rest/v1/rpc/solpulse_view", "POST", { k });
      const age = Math.round((Date.now() - Date.parse(data?.seen)) / 1000);
      label.textContent =
        "Workstation · " +
        (!data
          ? "Reconnect"
          : !data.seen
            ? "Awaiting first report"
            : age < -10
              ? "Check clock"
              : age < 95
                ? "Reporting · " + Math.max(0, age) + "s ago"
                : "Stale · " + new Date(data.seen).toLocaleString());
    } catch {
      label.textContent = "Workstation · Check failed";
    }
  }
  box.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    const code = field.value.trim();
    field.value = "";
    if (!/^[0-9a-f]{64}$/.test(code)) {
      note.textContent = "Use all 64 characters from pairing.txt.";
      return;
    }
    submit.disabled = true;
    note.textContent = "Checking the code…";
    try {
      const k = await hash("read:" + code),
        w = await hash(code),
        r = await hash(k);
      const existing = await request("/rest/v1/rpc/solpulse_view", "POST", {
        k,
      });
      if (
        !existing &&
        !(await request(
          "/rest/v1/rpc/solpulse_pair",
          "POST",
          { w, r },
          await token(),
        ))
      )
        throw Error();
      localStorage.setItem("sp-read", k);
      note.textContent =
        "Read key saved. Open SOL Pulse to check the report time. A running station normally reports within a minute.";
      await check();
    } catch {
      note.textContent =
        "Could not save the link. Check your connection and sign back into HQ.";
    } finally {
      submit.disabled = false;
    }
  };
  new MutationObserver(check).observe(pick, {
    attributes: true,
    attributeFilter: ["hidden"],
  });
  check();
  setInterval(check, 30000);
})();

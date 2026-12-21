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
  const panel = document.createElement("dialog");
  panel.style.cssText =
    "margin:0;padding:0;border:0;width:100vw;height:100dvh;max-width:none;max-height:none;overflow:hidden;background:#0b1017";
  document.body.append(panel);
  async function account() {
    if (pick.hidden || !session) throw Error("HQ session ended.");
    return request(
      "/rest/v1/rpc/solpulse_my_station",
      "POST",
      {},
      await token(),
    );
  }
  async function connectStation(w, r, k) {
    const own = await account();
    if (own) {
      if (await request("/rest/v1/rpc/solpulse_view", "POST", { k })) return;
      if (!confirm("Replace the workstation linked to this HQ account?"))
        throw Error("Pairing cancelled.");
    }
    const saved = await request(
      "/rest/v1/rpc/solpulse_pair",
      "POST",
      { w, r },
      await token(),
    );
    if (!saved || !(await account())) throw Error("Pairing was not confirmed.");
  }
  window.solPulseHost = Object.freeze({
    account,
    reverse300: async (known={}) => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      const active=session;
      const data=await request("/rest/v1/rpc/rv300_read","POST",{known},await token());
      if (active!==session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return data;
    },
    lab105: async (known="") => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read105","POST",{known},await token());
    },
    lab104: async (known="") => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read104","POST",{known},await token());
    },
    lab103: async (known="") => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read103","POST",{known},await token());
    },
    lab102: async (known="") => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read102","POST",{known},await token());
    },
    lab101: async (known="") => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read101","POST",{known},await token());
    },
    lab10: async (known="") => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read10","POST",{known},await token());
    },
    lab92: async (known='') => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      const auth=await token(),ext=known.startsWith('9.3:');
      const snap=await request("/rest/v1/rpc/solpulse_read93","POST",{known:ext?known.slice(4):''},auth);
      if(snap&&Date.now()-Date.parse(snap.seen)<150000)return snap;
      return (await request("/rest/v1/rpc/solpulse_read92","POST",{known:ext?'':known},auth))||snap;
    },
    lab91: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read91","POST",{},await token());
    },
    lab90: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read90","POST",{},await token());
    },
    lab81: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read81","POST",{},await token());
    },
    lab80: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read80","POST",{},await token());
    },
    lab79: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read79","POST",{},await token());
    },
    lab78: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read78","POST",{},await token());
    },
    research: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read72","POST",{},await token());
    },
    classic: async () => {
      if (!session || pick.hidden || !panel.open) throw Error("HQ inactive");
      return request("/rest/v1/rpc/solpulse_read70","POST",{},await token());
    },
    close: () => panel.close(),
  });
  const card = pick.querySelector(".choice-sol");
  function launch(system = false) {
    if (panel.open || pick.hidden || !session) return;
    const frame = document.createElement("iframe");
    frame.title = "SOL Pulse";
    frame.style.cssText = "width:100%;height:100%;display:block;border:0";
    frame.src = system ? "sol-pulse/archive.html?v=1001#system" : "sol-pulse/?v=1050rv3";
    panel.replaceChildren(frame);
    panel.showModal();
  }
  card.onclick = (e) => {
    if (!e.ctrlKey && !e.metaKey && !e.shiftKey) {
      e.preventDefault();
      launch();
    }
  };
  panel.onclose = () => {
    panel.replaceChildren();
    check();
    card.focus();
  };
  async function check() {
    if (pick.hidden) {
      if (panel.open) panel.close();
      if (box.open) box.close();
      label.textContent = "Workstation · Checking…";
      return;
    }
    if (document.hidden || panel.open || !session) return;
    const url = new URL(location.href);
    if (["pair", "open"].includes(url.searchParams.get("sol"))) {
      const isPair = url.searchParams.get("sol") === "pair";
      url.searchParams.delete("sol");
      history.replaceState(null, "", url);
      if(isPair) open.click(); else launch();
      return;
    }
    try {
      const data = await request("/rest/v1/rpc/solpulse_read70","POST",{},await token());
      const age = Math.round((Date.now() - Date.parse(data?.seen)) / 1000);
      label.textContent =
        "Workstation · " +
        (!data
          ? "Not paired"
          : !data.seen
            ? "Awaiting Classic install"
            : age < -10
              ? "Check clock"
              : age < 95
                ? "Classic · " + Math.max(0, age) + "s ago"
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
      await connectStation(w, r, k);
      note.textContent =
        "Paired with your HQ account. Open SOL Pulse to see the latest report. Allow one minute for the first upload.";
      await check();
    } catch (error) {
      note.textContent = error.message.includes("duplicate key")
        ? "This station is already paired with another account."
        : error.message;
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

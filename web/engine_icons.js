/* Engine identifiers, independent from translation/detection policy. */
(function (root) {
    "use strict";
    const logos = Object.freeze({
        bgi: "bgi.png", renpy: "renpy.png", rpgmaker: "rpgmaker.png",
        unity: "unity.png", godot: "godot.png", kirikiri: "kirikiri.png",
        wolf: "wolf.png", tyrano: "tyrano.png", gamemaker: "gamemaker.png",
        unreal: "unreal.png",
    });
    const abbreviations = Object.freeze({ bgi: "BGI", renpy: "RP", rpgmaker: "RM",
        unity: "U", godot: "G", kirikiri: "KR", wolf: "WOLF", tyrano: "TS",
        gamemaker: "GM", unreal: "UE", generic: "TXT" });
    const helpIds = Object.freeze({
        "help-engine-bgi": "bgi", "help-engine-rpgmaker": "rpgmaker",
        "help-engine-renpy": "renpy", "help-engine-xunity": "unity",
        "help-engine-wolf": "wolf", "help-engine-unity-arch": "unity",
        "help-engine-godot-pck": "godot", "help-engine-godot-frida": "godot",
        "help-engine-tyrano": "tyrano", "help-engine-kirikiri": "kirikiri",
        "help-engine-unity-assets": "unity", "help-engine-godot-plain": "godot",
        "help-engine-gamemaker": "gamemaker", "help-engine-unreal": "unreal",
        "help-engine-generic": "generic",
    });

    function family(value) {
        const name = String(value || "").toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]+/g, "");
        if (name.includes("bgi") || name.includes("ethornell") || name.includes("buriko")) return "bgi";
        if (name.includes("renpy")) return "renpy";
        if (name.includes("rpgmaker") || name.includes("rgss")) return "rpgmaker";
        if (name.includes("unity")) return "unity";
        if (name.includes("godot")) return "godot";
        if (name.includes("kirikiri") || name.includes("krkr") || name.includes("吉里吉里")) return "kirikiri";
        if (name.includes("wolf")) return "wolf";
        if (name.includes("tyrano")) return "tyrano";
        if (name.includes("gamemaker")) return "gamemaker";
        if (name.includes("unreal")) return "unreal";
        return "generic";
    }

    function create(value) {
        const key = family(value);
        const mark = document.createElement("span");
        mark.className = "engine-mark engine-mark-" + key;
        mark.setAttribute("aria-hidden", "true");
        mark.setAttribute("data-i18n-skip", "");
        function fallback() {
            mark.classList.add("engine-mark-fallback");
            mark.replaceChildren(document.createTextNode(abbreviations[key] || "TXT"));
        }
        if (!logos[key]) {
            fallback();
            return mark;
        }
        const image = document.createElement("img");
        image.alt = "";
        image.decoding = "async";
        image.addEventListener("error", () => {
            if (key === "bgi" && !image.src.endsWith("/bgi-monogram.png")) {
                image.src = "engine-icons/bgi-monogram.png";
            } else {
                fallback();
            }
        });
        // Values are a static allowlist; no engine name is interpolated into a URL.
        image.src = "engine-icons/" + logos[key];
        mark.append(image);
        return mark;
    }

    function renderHelp() {
        for (const [id, key] of Object.entries(helpIds)) {
            const nav = document.querySelector('.help-nav button[onclick*="' + id + '"]');
            if (nav && !nav.querySelector(".engine-mark")) nav.prepend(create(key));
            const title = document.querySelector("#" + id + " .engine-help-head h3");
            if (title && !title.querySelector(".engine-mark")) title.prepend(create(key));
        }
    }

    const api = Object.freeze({family, logos, create, renderHelp});
    if (typeof module !== "undefined" && module.exports) module.exports = api;
    if (root) root.EngineIcons = api;
})(typeof window !== "undefined" ? window : null);

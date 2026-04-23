"use client";

import { useEffect, useState } from "react";

import { navItems } from "@/lib/content";

export function FloatingNav() {
  const [activeId, setActiveId] = useState("hero");

  useEffect(() => {
    const sections = navItems
      .map((item) => document.getElementById(item.id))
      .filter(Boolean) as HTMLElement[];

    if (sections.length === 0) {
      return;
    }

    let ticking = false;

    const updateActiveSection = () => {
      const probe = window.scrollY + window.innerHeight * 0.32;
      let currentId = sections[0].id;

      for (const section of sections) {
        if (probe >= section.offsetTop - 24) {
          currentId = section.id;
        } else {
          break;
        }
      }

      setActiveId(currentId);
      ticking = false;
    };

    const onScroll = () => {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(updateActiveSection);
      }
    };

    updateActiveSection();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    window.addEventListener("hashchange", updateActiveSection);

    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      window.removeEventListener("hashchange", updateActiveSection);
    };
  }, []);

  return (
    <div className="fixed right-5 top-1/2 z-40 hidden -translate-y-1/2 xl:block">
      <nav className="panel flex flex-col gap-2 rounded-3xl p-3">
        {navItems.map((item) => {
          const active = item.id === activeId;
          return (
            <a
              key={item.id}
              href={`#${item.id}`}
              onClick={() => setActiveId(item.id)}
              className={`group flex items-center gap-3 rounded-2xl px-3 py-2 text-sm transition ${
                active
                  ? "bg-aurora-rose/15 text-white shadow-[0_0_24px_rgba(255,106,42,0.14)]"
                  : "text-slate hover:bg-aurora-rose/10 hover:text-white"
              }`}
            >
              <span
                className={`h-2.5 w-2.5 rounded-full transition ${
                  active
                    ? "bg-aurora-amber shadow-[0_0_20px_rgba(255,179,102,0.55)]"
                    : "bg-white/20 group-hover:bg-aurora-amber"
                }`}
              />
              <span>{item.label}</span>
            </a>
          );
        })}
      </nav>
    </div>
  );
}

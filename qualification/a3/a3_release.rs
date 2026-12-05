// Scratch executable for the upstream d351740 GTK release-activation qualification.
use nsh_core::{
    element::desktop::{current_window, window},
    keymap::{Key, Keystroke, Modifiers},
    platform::Lifecycle,
    prelude::*,
};
use nsh_platform_linux as platform;
use std::sync::atomic::{AtomicUsize, Ordering};

static OPT: AtomicUsize = AtomicUsize::new(0);
static ORD: AtomicUsize = AtomicUsize::new(0);

fn commit(name: &str) {
    let counter = if name == "ord" { &ORD } else { &OPT };
    let n = counter.fetch_add(1, Ordering::SeqCst) + 1;
    println!("A3 action {name} {n}");
}

fn owner() -> impl IntoElement {
    let opt = element_ref();
    let ord = element_ref();
    let enabled = signal(true);
    let shown = signal(true);
    let has_hook = std::env::var("A3_WINDOW_HOOK").as_deref() != Ok("0");
    println!("A3 mount owner hook={has_hook}");
    view().flex_1().on_key_down(move |e: &KeyEvent| {
        if e.repeat { return; }
        match e.key.as_ref() {
            "F8" => opt.focus(),
            "F9" => ord.focus(),
            "F6" => { let next = !enabled.get(); enabled.set(next); println!("A3 enabled {next}"); }
            "F7" => { let next = !shown.get(); shown.set(next); println!("A3 shown {next}"); }
            "F12" => println!("A3 fence {} {}", OPT.load(Ordering::SeqCst), ORD.load(Ordering::SeqCst)),
            _ => {}
        }
    }).child(when(move || shown.get(), move || {
        let arm = stored(None::<String>);
        let focus = stored(false);
        let win = current_window();
        win.on_focus_change(move |yes| {
            println!("A3 window owner {yes}");
            if !yes && has_hook { arm.replace(None); }
        });
        effect(move || {
            let state = lifecycle();
            let eligible = enabled.get();
            println!("A3 lifecycle {} enabled={eligible}", state.name());
            if state != Lifecycle::Active || !eligible { arm.replace(None); }
        });
        cleanup(move || println!("A3 unmounted opt"));
        println!("A3 mounted opt");
        view().focusable(true).role(AccessibilityRole::Button).label("A3 Opt").element_ref(&opt)
            .w_full().h(px(108.0)).disabled(move || !enabled.get())
            .capture_keys(KeyCapture::keys([Key::Enter, Key::Escape].map(|key| Keystroke { modifiers: Modifiers::default(), key })))
            .on_focus(move || { focus.replace(true); println!("A3 focus opt true"); })
            .on_blur(move || { focus.replace(false); arm.replace(None); println!("A3 focus opt false"); })
            .on_press(|| commit("opt-press"))
            .on_key_down(move |e: &KeyEvent| {
                println!("A3 down opt {} {} rep={} cap={}", e.key, e.code, e.repeat, e.default_prevented);
                if e.key.as_ref() == "Escape" || e.modifiers != Modifiers::default() {
                    arm.replace(None);
                } else if e.key.as_ref() == "Enter" && !e.code.is_empty() && !e.repeat && e.default_prevented
                    && focus.with(|yes| *yes) && enabled.get() && arm.with(|pending| pending.is_none())
                {
                    arm.replace(Some(e.code.to_string()));
                    println!("A3 armed {}", e.code);
                }
            })
            .on_key_up(move |e: &KeyEvent| {
                println!("A3 up opt {} {} cap={}", e.key, e.code, e.default_prevented);
                if e.key.as_ref() == "Enter" && arm.with(|a| a.as_deref() == Some(e.code.as_ref())) {
                    arm.replace(None);
                    if enabled.get() && focus.with(|yes| *yes) && win.state().is_some_and(|s| s.focused)
                        && lifecycle() == Lifecycle::Active && e.modifiers == Modifiers::default()
                    {
                        commit("opt-release");
                    }
                }
            })
            .child(text("A3 Opt"))
    })).child(
        view().focusable(true).role(AccessibilityRole::Button).label("A3 Ordinary")
            .element_ref(&ord).w_full().h(px(108.0)).on_press(|| commit("ord"))
            .on_focus(|| println!("A3 focus ord true"))
            .on_blur(|| println!("A3 focus ord false"))
            .on_key_down(|e: &KeyEvent| println!("A3 down ord {} {}", e.key, e.code))
            .on_key_up(|e: &KeyEvent| println!("A3 up ord {} {}", e.key, e.code))
            .child(text("A3 Ordinary"))
    )
}

#[component]
fn Fixture() -> impl IntoElement {
    view().child(window().id("owner").title("A3 Owner".to_string()).content(owner))
        .child(window().id("peer").title("A3 Peer".to_string()).content(|| {
            current_window().on_focus_change(|yes| println!("A3 window peer {yes}"));
            view().flex_1().child(text("Sibling toplevel, same app"))
        }))
}

fn main() -> impl std::process::Termination {
    let (ma, mi, mc) = (platform::gtk4::major_version(), platform::gtk4::minor_version(), platform::gtk4::micro_version());
    println!("A3 runtime {ma}.{mi}.{mc}");
    assert!(ma == 4 && mi >= 16, "live GTK >= 4.16 required");
    let id = "org.example.NshA3Qualification";
    platform::run_app(platform::AppSource::Rust(platform::Root::of::<Fixture>().app_id(id)),
        platform::AppOptions { title: "A3 Qualification".into(), app_id: id.into(), size: (420, 300), ..Default::default() })
}

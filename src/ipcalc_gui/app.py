#!/usr/bin/env python3
"""IP Calculator (IPv4 / IPv6) - Modern GTK4 + libadwaita replacement for gip."""
import csv
import ipaddress
import itertools
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk

APP_VERSION = "0.2.0"



def format_ipv4_binary(ip: ipaddress.IPv4Address) -> str:
    return ".".join(f"{b:08b}" for b in ip.packed)


def format_ipv4_hex(ip: ipaddress.IPv4Address) -> str:
    return ".".join(f"{b:02X}" for b in ip.packed)


def format_ipv6_binary(ip: ipaddress.IPv6Address) -> str:
    bits = f"{int(ip):0128b}"
    return ":".join(bits[i : i + 16] for i in range(0, 128, 16))


def ip_type_label(net: ipaddress.IPv4Network | ipaddress.IPv6Network) -> str:
    if isinstance(net, ipaddress.IPv4Network):
        cgnat = ipaddress.IPv4Network("100.64.0.0/10")
        if net.subnet_of(cgnat):
            return "CGNAT (RFC 6598)"
        if net.is_loopback:
            return "Loopback"
        if net.is_link_local:
            return "Link-Local (APIPA)"
        if net.is_multicast:
            return "Multicast"
        if net.is_private:
            return "Privada (RFC 1918 / Reservada)"
        if net.is_global:
            return "Pública (Global)"
        return "Reservada / Especial"

    if net.is_loopback:
        return "Loopback (::1)"
    if net.is_link_local:
        return "Link-Local (fe80::/10)"
    if net.is_multicast:
        return "Multicast (ff00::/8)"
    if net.is_private:
        return "ULA / Privada (fc00::/7)"
    if net.is_global:
        return "Global Unicast (GUA)"
    return "Reservada / Especial"


class IPCalcWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application):
        super().__init__(application=app, title="IP Calculator (IPv4 / IPv6)")
        self.set_default_size(900, 700)

        self._subnet_page = 0
        self._last_subnets_objs = []
        self._last_subnets_lines = []

        toolbar = Adw.ToolbarView()
        self.set_content(toolbar)

        header = Adw.HeaderBar()
        self.view_stack = Adw.ViewStack()
        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self.view_stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(self.view_stack)

        toolbar.add_top_bar(header)
        toolbar.set_content(self.toast_overlay)

        self.view_stack.add_titled_with_icon(
            self._build_analyzer_tab(),
            "analyzer",
            "Analisador",
            "preferences-system-network-symbolic",
        )
        self.view_stack.add_titled_with_icon(
            self._build_range_tab(),
            "range",
            "Range → Prefixos",
            "format-indent-more-symbolic",
        )
        self.view_stack.add_titled_with_icon(
            self._build_subnet_tab(),
            "subnets",
            "Sub-redes",
            "network-workgroup-symbolic",
        )

        css = Gtk.CssProvider()
        css.load_from_data(
            b"""
            .mono { font-family: monospace; }
            .dim-err { color: @error_color; }
            """
        )
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        self._update_analyzer()

    def _toast(self, msg: str):
        self.toast_overlay.add_toast(Adw.Toast.new(msg))

    def _copy(self, text: str, label: str = "Copiado para a área de transferência"):
        Gdk.Display.get_default().get_clipboard().set(text)
        self._toast(label)

    # ------------------------------------------------------------------
    # ABA 1: ANALISADOR
    # ------------------------------------------------------------------
    def _build_analyzer_tab(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        clamp = Adw.Clamp(maximum_size=780)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(16)

        in_group = Adw.PreferencesGroup(
            title="Entrada (aceita IPv4, IPv6 ou notação CIDR)"
        )
        self.an_ip_row = Adw.EntryRow(title="Endereço IP ou CIDR (ex: 198.19.59.1/24 ou 2001:db8::1/48)")
        self.an_ip_row.connect("changed", lambda *_: self._on_an_ip_changed())
        in_group.add(self.an_ip_row)

        self._syncing_mask = False
        self.an_mask_row = Adw.EntryRow(title="Máscara de Sub-rede IPv4 (setas ↑/→ aumentam, ↓/← diminuem)")
        self.an_mask_row.connect("changed", lambda *_: self._on_an_mask_changed())
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        key_ctrl.connect("key-pressed", self._on_mask_key_pressed)
        self.an_mask_row.add_controller(key_ctrl)
        in_group.add(self.an_mask_row)

        self.an_prefix_row = Adw.SpinRow.new_with_range(0, 128, 1)
        self.an_prefix_row.set_title("Prefixo (CIDR /n)")
        self.an_prefix_row.set_value(24)
        self.an_prefix_row.connect("notify::value", lambda *_: self._update_analyzer())
        in_group.add(self.an_prefix_row)

        self.an_err_label = Gtk.Label(xalign=0)
        self.an_err_label.add_css_class("dim-err")
        self.an_err_label.set_visible(False)

        self.an_out_group = Adw.PreferencesGroup(title="Saída")
        self._an_out_rows = []

        self.an_rep_group = Adw.PreferencesGroup(title="Binário e Hexadecimal")
        self._an_rep_rows = []

        box.append(in_group)
        box.append(self.an_err_label)
        box.append(self.an_out_group)
        box.append(self.an_rep_group)

        clamp.set_child(box)
        scroll.set_child(clamp)
        return scroll

    def _on_an_ip_changed(self):
        txt = self.an_ip_row.get_text().strip()
        if "/" in txt:
            try:
                net = ipaddress.ip_network(txt, strict=False)
                self.an_prefix_row.set_value(net.prefixlen)
                if isinstance(net, ipaddress.IPv4Network):
                    self.an_mask_row.set_text(str(net.netmask))
            except ValueError:
                pass
        self._update_analyzer()

    def _on_mask_key_pressed(self, _ctrl, keyval, _keycode, _state):
        if keyval in (Gdk.KEY_Up, Gdk.KEY_Right):
            delta = 1
        elif keyval in (Gdk.KEY_Down, Gdk.KEY_Left):
            delta = -1
        else:
            return False

        cur = int(self.an_prefix_row.get_value())
        new_p = max(0, min(32, cur + delta))
        if new_p != cur:
            self._syncing_mask = True
            try:
                self.an_prefix_row.set_value(new_p)
                net = ipaddress.IPv4Network(f"0.0.0.0/{new_p}")
                self.an_mask_row.set_text(str(net.netmask))
            finally:
                self._syncing_mask = False
            self._update_analyzer()
        return True

    def _on_an_mask_changed(self):
        if getattr(self, "_syncing_mask", False):
            return
        mask_txt = self.an_mask_row.get_text().strip()
        if not mask_txt:
            return
        try:
            net = ipaddress.IPv4Network(f"0.0.0.0/{mask_txt}", strict=False)
            if int(self.an_prefix_row.get_value()) != net.prefixlen:
                self.an_prefix_row.set_value(net.prefixlen)
        except ValueError:
            pass

    def _set_group_rows(self, group: Adw.PreferencesGroup, cache: list, items: list):
        for i, (title, val, mono) in enumerate(items):
            if i < len(cache):
                row, lbl, state = cache[i]
                row.set_title(title)
                lbl.set_text(val)
                if mono:
                    lbl.add_css_class("mono")
                else:
                    lbl.remove_css_class("mono")
                state["val"] = val
                row.set_visible(True)
            else:
                row = Adw.ActionRow(title=title)
                lbl = Gtk.Label(label=val, selectable=True, xalign=1)
                lbl.set_wrap(True)
                if mono:
                    lbl.add_css_class("mono")
                state = {"val": val}
                btn = Gtk.Button(icon_name="edit-copy-symbolic", valign=Gtk.Align.CENTER)
                btn.add_css_class("flat")
                btn.set_tooltip_text("Copiar")
                btn.connect("clicked", lambda _b, s=state: self._copy(s["val"]))
                row.add_suffix(lbl)
                row.add_suffix(btn)
                group.add(row)
                cache.append((row, lbl, state))
        for j in range(len(items), len(cache)):
            cache[j][0].set_visible(False)

    def _update_analyzer(self):
        raw = self.an_ip_row.get_text().strip()
        ip_part = raw.split("/")[0].strip()
        if not ip_part:
            self.an_err_label.set_visible(False)
            self.an_mask_row.set_sensitive(True)
            self.an_out_group.set_visible(False)
            self.an_rep_group.set_visible(False)
            self._set_group_rows(self.an_out_group, self._an_out_rows, [])
            self._set_group_rows(self.an_rep_group, self._an_rep_rows, [])
            return
        try:
            ip = ipaddress.ip_address(ip_part)
        except ValueError:
            self.an_err_label.set_text("Endereço IP inválido.")
            self.an_err_label.set_visible(True)
            return

        prefix = int(self.an_prefix_row.get_value())
        max_p = 32 if ip.version == 4 else 128
        if prefix > max_p:
            prefix = max_p
            self.an_prefix_row.set_value(max_p)

        self.an_mask_row.set_sensitive(ip.version == 4)
        self.an_err_label.set_visible(False)

        net = ipaddress.ip_network(f"{ip}/{prefix}", strict=False)
        first, last = net.network_address, net.broadcast_address

        if ip.version == 4:
            if prefix == 32:
                usable, usable_range = 1, f"{first}"
            elif prefix == 31:
                usable, usable_range = 2, f"{first} - {last} (RFC 3021)"
            else:
                usable = max(0, net.num_addresses - 2)
                usable_range = f"{first + 1} - {last - 1}"

            out_items = [
                ("Bloco CIDR", str(net), True),
                ("Tipo / RFC", ip_type_label(net), False),
                ("Endereço de Rede", str(first), True),
                ("Broadcast", str(last), True),
                ("Máscara de Rede", str(net.netmask), True),
                ("Wildcard Mask", str(net.hostmask), True),
                ("Faixa de Hosts", usable_range, True),
                ("Hosts utilizáveis", f"{usable:,}".replace(",", "."), False),
                ("Total (com rede/bcast)", f"{net.num_addresses:,}".replace(",", "."), False),
            ]
            rep_items = [
                ("IP (Binário)", format_ipv4_binary(ip), True),
                ("Máscara (Binário)", format_ipv4_binary(net.netmask), True),
                ("Rede (Binário)", format_ipv4_binary(first), True),
                ("Broadcast (Binário)", format_ipv4_binary(last), True),
                ("IP (Hex)", format_ipv4_hex(ip), True),
                ("Máscara (Hex)", format_ipv4_hex(net.netmask), True),
                ("Rede (Hex)", format_ipv4_hex(first), True),
                ("Broadcast (Hex)", format_ipv4_hex(last), True),
            ]
        else:
            n64 = f"{1 << (64 - prefix):,}".replace(",", ".") if prefix <= 64 else "< 1 (/64)"
            n56 = f"{1 << (56 - prefix):,}".replace(",", ".") if prefix <= 56 else "< 1 (/56)"
            out_items = [
                ("Bloco CIDR", str(net), True),
                ("Tipo / Escopo", ip_type_label(net), False),
                ("IP Expandido", ip.exploded, True),
                ("Rede Expandida", first.exploded, True),
                ("Endereço Final", last.exploded, True),
                ("Total de endereços", f"2^{128 - prefix}", False),
                ("Sub-redes /64", n64, False),
                ("Sub-redes /56", n56, False),
            ]
            rep_items = [
                ("IP (Binário)", format_ipv6_binary(ip), True),
                ("Rede (Binário)", format_ipv6_binary(first), True),
            ]

        self.an_out_group.set_visible(True)
        self.an_rep_group.set_visible(True)
        self._set_group_rows(self.an_out_group, self._an_out_rows, out_items)
        self._set_group_rows(self.an_rep_group, self._an_rep_rows, rep_items)

    # ------------------------------------------------------------------
    # ABA 2: RANGE -> PREFIXOS
    # ------------------------------------------------------------------
    def _build_range_tab(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(16)

        group = Adw.PreferencesGroup(title="Converter intervalo em prefixos CIDR agregados")
        self.rg_start = Adw.EntryRow(title="IP Inicial (ex: 198.19.59.0 ou 2001:db8::)")
        self.rg_end = Adw.EntryRow(title="IP Final (ex: 198.19.59.255 ou 2001:db8::ffff)")
        group.add(self.rg_start)
        group.add(self.rg_end)

        btn_row = Gtk.Box(spacing=8)
        calc_btn = Gtk.Button(label="Converter")
        calc_btn.add_css_class("suggested-action")
        calc_btn.connect("clicked", lambda *_: self._calc_range())
        copy_btn = Gtk.Button(label="Copiar todos")
        copy_btn.connect("clicked", lambda *_: self._copy_range())
        btn_row.append(calc_btn)
        btn_row.append(copy_btn)

        self.rg_status = Gtk.Label(xalign=0, label="")
        scroll = Gtk.ScrolledWindow(vexpand=True)
        self.rg_text = Gtk.TextView(editable=False, monospace=True)
        self.rg_text.set_left_margin(12)
        self.rg_text.set_top_margin(10)
        scroll.set_child(self.rg_text)

        box.append(group)
        box.append(btn_row)
        box.append(self.rg_status)
        box.append(scroll)
        return box

    def _calc_range(self):
        try:
            start = ipaddress.ip_address(self.rg_start.get_text().strip())
            end = ipaddress.ip_address(self.rg_end.get_text().strip())
            if start.version != end.version:
                raise ValueError("Os dois IPs precisam ser da mesma versão (IPv4 ou IPv6).")
            if int(start) > int(end):
                raise ValueError("IP inicial não pode ser maior que o IP final.")
            nets = list(ipaddress.summarize_address_range(start, end))
            lines = [
                f"{str(n):<20}  {n.netmask}" if n.version == 4 else f"{n}"
                for n in nets
            ]
            self.rg_text.get_buffer().set_text("\n".join(lines))
            self.rg_status.set_text(f"{len(nets)} prefixo(s) CIDR gerado(s).")
        except ValueError as e:
            self.rg_status.set_text(f"Erro: {e}")
            self.rg_text.get_buffer().set_text("")

    def _copy_range(self):
        buf = self.rg_text.get_buffer()
        txt = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        if txt:
            self._copy(txt, "Lista de prefixos copiada.")

    # ------------------------------------------------------------------
    # ABA 3: SUB-REDES (IPv4 / IPv6 + PAGINAÇÃO + EXPORTAR CSV)
    # ------------------------------------------------------------------
    def _build_subnet_tab(self) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        for m in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{m}")(16)

        group = Adw.PreferencesGroup(title="Dividir bloco CIDR em sub-redes")
        self.sn_input = Adw.EntryRow(title="Bloco CIDR (ex: 198.19.59.0/24 ou 2001:db8::/48)")
        group.add(self.sn_input)

        self.sn_prefix = Adw.SpinRow.new_with_range(0, 128, 1)
        self.sn_prefix.set_title("Sub-rede com prefixo (/n)")
        self.sn_prefix.set_value(26)
        group.add(self.sn_prefix)

        self.sn_limit = Adw.SpinRow.new_with_range(10, 10000, 100)
        self.sn_limit.set_title("Máximo por página")
        self.sn_limit.set_value(1000)
        group.add(self.sn_limit)

        controls = Gtk.Box(spacing=8)
        calc_btn = Gtk.Button(label="Calcular")
        calc_btn.add_css_class("suggested-action")
        calc_btn.connect("clicked", lambda *_: self._calc_subnets(reset_page=True))

        prev_btn = Gtk.Button(label="◀ Anterior")
        prev_btn.connect("clicked", lambda *_: self._change_page(-1))

        next_btn = Gtk.Button(label="Próxima ▶")
        next_btn.connect("clicked", lambda *_: self._change_page(1))

        copy_btn = Gtk.Button(label="Copiar página")
        copy_btn.connect("clicked", lambda *_: self._copy_subnets())

        csv_btn = Gtk.Button(label="Exportar CSV")
        csv_btn.connect("clicked", lambda *_: self._export_subnets_csv())

        for b in (calc_btn, prev_btn, next_btn, copy_btn, csv_btn):
            controls.append(b)

        self.sn_status = Gtk.Label(xalign=0, label="")
        scroll = Gtk.ScrolledWindow(vexpand=True)
        self.sn_text = Gtk.TextView(editable=False, monospace=True)
        self.sn_text.set_left_margin(12)
        self.sn_text.set_top_margin(10)
        scroll.set_child(self.sn_text)

        box.append(group)
        box.append(controls)
        box.append(self.sn_status)
        box.append(scroll)
        return box

    def _change_page(self, delta: int):
        new_p = max(0, self._subnet_page + delta)
        if new_p != self._subnet_page:
            self._subnet_page = new_p
            self._calc_subnets(reset_page=False)

    def _calc_subnets(self, reset_page: bool = True):
        if reset_page:
            self._subnet_page = 0
        try:
            net = ipaddress.ip_network(self.sn_input.get_text().strip(), strict=False)
            new_p = int(self.sn_prefix.get_value())
            if new_p < net.prefixlen:
                raise ValueError(f"O novo prefixo (/{new_p}) deve ser >= /{net.prefixlen}.")
            max_p = 32 if net.version == 4 else 128
            if new_p > max_p:
                raise ValueError(f"Prefixo inválido para IPv{net.version}.")

            limit = int(self.sn_limit.get_value())
            total = 1 << (new_p - net.prefixlen)
            start_idx = self._subnet_page * limit
            if start_idx >= total:
                self._subnet_page = max(0, (total - 1) // limit)
                start_idx = self._subnet_page * limit

            gen = net.subnets(new_prefix=new_p)
            page_items = list(itertools.islice(gen, start_idx, start_idx + limit))
            lines = [
                f"{str(s):<20}  {s.netmask}" if s.version == 4 else f"{s}"
                for s in page_items
            ]

            self._last_subnets_objs = page_items
            self._last_subnets_lines = lines
            self.sn_text.get_buffer().set_text("\n".join(lines))
            end_idx = start_idx + len(page_items)
            self.sn_status.set_text(
                f"Exibindo {start_idx + 1:,}–{end_idx:,} de {total:,} sub-redes (/{new_p}).".replace(",", ".")
            )
        except ValueError as e:
            self.sn_status.set_text(f"Erro: {e}")
            self.sn_text.get_buffer().set_text("")

    def _copy_subnets(self):
        if self._last_subnets_lines:
            self._copy("\n".join(self._last_subnets_lines), "Página atual copiada.")

    def _export_subnets_csv(self):
        if not self._last_subnets_objs:
            self._toast("Calcule as sub-redes antes de exportar.")
            return
        dialog = Gtk.FileDialog(title="Exportar sub-redes (página atual)")
        dialog.set_initial_name("subredes.csv")

        def on_done(d, res):
            try:
                gfile = d.save_finish(res)
                path = gfile.get_path()
                with open(path, "w", newline="", encoding="utf-8") as fh:
                    writer = csv.writer(fh)
                    writer.writerow(["prefixo", "rede", "broadcast_ou_fim", "mascara", "total_ips"])
                    for s in self._last_subnets_objs:
                        writer.writerow([
                            str(s),
                            str(s.network_address),
                            str(s.broadcast_address),
                            str(s.netmask) if s.version == 4 else "",
                            s.num_addresses,
                        ])
                self._toast(f"CSV salvo em {path}")
            except Exception as exc:
                self._toast(f"Exportação cancelada/erro: {exc}")

        dialog.save(self, None, on_done)


class IPCalcApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="br.net.ipcalc.gui",
            flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
        )

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = IPCalcWindow(self)
        win.present()


if __name__ == "__main__":
    app = IPCalcApp()
    sys.exit(app.run(sys.argv))

# ipcalc-gui

Calculadora moderna de endereçamento **IPv4 e IPv6** para Linux (GNOME), escrita em Python com **GTK4 + libadwaita**, criada para substituir o antigo `gip`.

## Funcionalidades
- **Analisador (IPv4 / IPv6):** aceita IP + máscara/prefixo ou notação CIDR; exibe rede, broadcast, wildcard mask, faixa de hosts (com suporte a `/31` RFC 3021 e `/32`), tipo/RFC (incluindo CGNAT RFC 6598 e ULA/GUA), binário e hexadecimal com cópia em um clique.
- **Range → Prefixos:** converte qualquer intervalo `IP inicial - IP final` (IPv4 ou IPv6) em prefixos CIDR agregados.
- **Calculadora de Sub-redes:** divide blocos CIDR em sub-redes menores com **paginação configurável** (evitando travamentos em blocos IPv6 grandes), cópia rápida e exportação CSV.

## Dependências (Ubuntu / Debian)
```bash
apt install -y python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

## Execução
```bash
python3 /media/big/Desenvolvimento/ipcalc_gui/src/ipcalc_gui/app.py
```

## Empacotamento `.deb`
```bash
./build_deb.sh
```

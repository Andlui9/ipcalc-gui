# ipcalc-gui

Calculadora moderna de endereçamento **IPv4 e IPv6** para Linux (GNOME), escrita em Python com **GTK4 + libadwaita**, criada para substituir o antigo `gip`.

## Funcionalidades
- **Analisador (IPv4 / IPv6):**
  - Aceita IP + máscara/prefixo ou notação CIDR; exibe rede, broadcast, wildcard mask, faixa de hosts (com suporte a `/31` RFC 3021 e `/32`), tipo/RFC (incluindo CGNAT RFC 6598 e ULA/GUA), binário e hexadecimal com cópia em um clique.
  - Campos iniciam limpos com exemplos nos rótulos nativos do `Adw.EntryRow` (sem sobreposição de texto).
  - Grupos de saída ocultos enquanto não houver um IP válido digitado.
  - **Atalho de teclado no campo Máscara IPv4:** setas `↑` / `→` aumentam o prefixo (`+1`) e `↓` / `←` diminuem (`-1`), atualizando a máscara e os cálculos em tempo real.
  - Reaproveitamento de widgets na atualização para resposta rápida ao alterar o prefixo.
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
dpkg -i dist/ipcalc-gui_0.2.0_all.deb
```

## Licença
Este projeto é distribuído sob a licença **GNU General Public License v3.0 (GPLv3)**. Veja o arquivo [LICENSE](LICENSE) para mais detalhes.

> **Isenção de responsabilidade:** Este software é fornecido "no estado em que se encontra", **sem qualquer garantia**, expressa ou implícita. Os autores e mantenedores **não assumem nenhuma responsabilidade** pelo funcionamento, precisão dos cálculos ou quaisquer danos diretos ou indiretos decorrentes do uso deste programa. Consulte as seções 15 e 16 da [GNU General Public License v3.0](LICENSE) para mais detalhes.

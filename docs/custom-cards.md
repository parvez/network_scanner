# Make your own cards

Network Scanner [comes with three cards](https://github.com/parvez/network_scanner#dashboard-cards). To design your own, use the sensors' attributes with other cards. These are examples to start from.

Entity IDs below are for a new install. If you upgraded from 1.x, your sensor is still `sensor.network_scanner`.

## Markdown card

```yaml
type: markdown
content: |
  ## Devices

  | IP Address | MAC Address | Name | Type | Hostname | Vendor | Last seen |
  |------------|-------------|------|------|----------|--------|-----------|
  {% for device in state_attr('sensor.network_scanner_devices', 'devices') or [] -%}
  | {{ device.ip }} | {{ device.mac }} | {{ device.name }} | {{ device.type }} | {{ device.hostname }} | {{ device.vendor }} | {{ time_since(as_datetime(device.last_seen)) }} ago |
  {% endfor %}
```

For the inactive devices:

```yaml
type: markdown
content: |
  ## Inactive devices

  | Name | Last IP | MAC Address | Last seen |
  |------|---------|-------------|-----------|
  {% for device in state_attr('sensor.network_scanner_inactive_devices', 'devices') or [] -%}
  | {{ device.name }} | {{ device.ip }} | {{ device.mac }} | {{ time_since(as_datetime(device.last_seen)) ~ ' ago' if device.last_seen else 'never' }} |
  {% endfor %}
```

![Network Scanner Device List](https://github.com/parvez/network_scanner/assets/126749/64309b93-a8cd-43b6-93ab-58d55a4aac32)

## Flex Table card

Thanks to [@gridlockjoe](https://github.com/gridlockjoe), you can also use the [Flex Table](https://github.com/custom-cards/flex-table-card) card:

```yaml
type: custom:flex-table-card
title: Devices
entities:
  include: sensor.network_scanner_devices
sort_by: x.ip+
columns:
  - name: IP Address
    data: devices
    modify: x.ip
  - name: MAC Address
    data: devices
    modify: x.mac
  - name: Name
    data: devices
    modify: x.name
  - name: Type
    data: devices
    modify: x.type
  - name: Hostname
    data: devices
    modify: x.hostname
  - name: Vendor
    data: devices
    modify: x.vendor
  - name: Last seen
    data: devices
    modify: new Date(x.last_seen).toLocaleString()
```

![Network Scanner Device List](https://github.com/parvez/network_scanner/assets/126749/b55f58ee-2f89-415f-b09b-fc457e52a074)

And a second table for the inactive devices:

```yaml
type: custom:flex-table-card
title: Inactive devices
entities:
  include: sensor.network_scanner_inactive_devices
columns:
  - name: Name
    data: devices
    modify: x.name
  - name: Last IP
    data: devices
    modify: x.ip
  - name: MAC Address
    data: devices
    modify: x.mac
  - name: Last seen
    data: devices
    modify: "x.last_seen ? new Date(x.last_seen).toLocaleString() : 'never'"
```

### Compact layout for phones

Wide tables get cramped on a phone. These versions stack the details inside each cell, so each table needs only three columns, and add a search box:

```plaintext
Device                    IP             Details
NEW Unknown Device        192.168.1.47   Espressif Inc.
Living room light · 24:…                 ● Seen 12 min ago
                                         ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
Brother Printer (Printer) 192.168.1.10   Brother HL-L2350DW
BC:14:14:F1:81:1B                        ● Online · 3 h · 2.35 ms
                                         ▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬▬
```

Active devices:

```yaml
type: custom:flex-table-card
title: Active devices
enable_search: true
entities:
  include: sensor.network_scanner_devices
sort_by: ip+
columns:
  - id: ip
    data: devices
    hidden: true
    modify: x.ip.split('.').map(n => n.padStart(3, '0')).join('.')
  - name: Device
    data: devices
    modify: >-
      (x.first_seen && Date.now() - new Date(x.first_seen) < 864e5
      ? '<span style="background:#29b6f6;color:#fff;border-radius:4px;padding:0 4px;font-size:10px">NEW</span> ' : '')
      + '<b>' + x.name + '</b>'
      + (x.type && x.type !== 'Unknown Device'
      ? ' <span style="border:1px solid #ab47bc;color:#ab47bc;border-radius:8px;padding:0 6px;font-size:10px">' + x.type + '</span>' : '')
      + '<br><small>' + (x.ha_name && x.name === 'Unknown Device' ? x.ha_name + ' · ' : '') + x.mac + '</small>'
  - name: IP
    data: devices
    modify: x.ip
  - name: Details
    data: devices
    modify: >-
      ((ago, bar) =>
      (x.manufacturer ? x.manufacturer + (x.model ? ' ' + x.model : '') : x.vendor)
      + (x.hostname ? '<br><small>' + x.hostname.replace(/</g, '&lt;') + '</small>' : '')
      + '<br><small style="color:' + (x.in_latest_scan === false ? '#ffa726' : '#66bb6a') + '">● '
      + (x.in_latest_scan === false ? 'Seen ' + ago(x.last_seen) + ' ago'
      : 'Online' + (x.online_since ? ' · ' + ago(x.online_since) : ''))
      + (x.response_time != null ? ' · ' + x.response_time + ' ms' : '')
      + '</small>' + bar(x.online_periods || []))
      (t => (m => m < 1 ? 'just now' : m < 60 ? m + ' min' : m < 1440 ? Math.floor(m / 60) + ' h' : Math.floor(m / 1440) + ' d')(Math.round((Date.now() - new Date(t)) / 60000)),
      p => (w => '<div style="position:relative;height:4px;margin-top:4px;border-radius:2px;background:#ef535055">'
      + p.map(([a, b], i) => (s => (e => '<div style="position:absolute;top:0;bottom:0;left:' + s + '%;width:' + Math.max(e - s, 0.5) + '%;border-radius:2px;background:#66bb6a"></div>')
      (i === p.length - 1 && x.status === 'active' ? 100 : Math.min(100, (new Date(b) - w) / 864000)))
      (Math.max(0, (new Date(a) - w) / 864000))).join('')
      + '</div>')(Date.now() - 864e5))
```

Inactive devices:

```yaml
type: custom:flex-table-card
title: Inactive devices
enable_search: true
entities:
  include: sensor.network_scanner_inactive_devices
columns:
  - name: Device
    data: devices
    modify: >-
      '<b>' + x.name + '</b>'
      + (x.type ? ' <span style="border:1px solid #ab47bc;color:#ab47bc;border-radius:8px;padding:0 6px;font-size:10px">' + x.type + '</span>' : '')
      + '<br><small>' + x.mac + '</small>'
  - name: IP
    data: devices
    modify: "x.ip || '—'"
  - name: Last seen
    data: devices
    modify: >-
      ((bar) =>
      (x.manufacturer || x.vendor ? (x.manufacturer || x.vendor) + '<br>' : '')
      + '<small style="color:#ef5350">● '
      + (x.last_seen ? (m => m < 60 ? m + ' min ago' : m < 1440 ? Math.floor(m / 60) + ' h ago' : Math.floor(m / 1440) + ' d ago')(Math.round((Date.now() - new Date(x.last_seen)) / 60000)) : 'never')
      + '</small>' + bar(x.online_periods || []))
      (p => (w => '<div style="position:relative;height:4px;margin-top:4px;border-radius:2px;background:#ef535055">'
      + p.map(([a, b]) => (s => (e => '<div style="position:absolute;top:0;bottom:0;left:' + s + '%;width:' + Math.max(e - s, 0.5) + '%;border-radius:2px;background:#66bb6a"></div>')
      (Math.min(100, (new Date(b) - w) / 864000)))
      (Math.max(0, (new Date(a) - w) / 864000))).join('')
      + '</div>')(Date.now() - 864e5))
```

- **NEW** marks devices first seen in the last 24 hours.
- **Type pill:** the type you gave a device in **Known devices**, such as *Printer*.
- **Status:** green "Online · 3 h" for devices the latest scan found; amber "Seen 12 min ago" for devices kept active by the grace period; red for inactive devices. Response times show after the status when nmap reports one.
- **Brand:** the brand and model from Home Assistant's own device, if there is one with the same MAC address, otherwise the vendor from macwho or nmap. An unknown device that Home Assistant knows shows its Home Assistant name above the MAC address.
- **Uptime bar:** the last 24 hours, left to right; green while the device was active.
- **Sorting:** the hidden `ip` column pads each part of the address with zeros, so `192.168.1.9` sorts before `192.168.1.10`. The inactive table has no `sort_by`, so it keeps the sensor's order, most recently seen first.
- **Hostnames:** `.replace(/</g, '&lt;')` keeps an unusual hostname reported by a device from breaking the layout.
- **Times and bars** refresh when the sensors update, which is at each scan.
- **Inactive IP column:** it shows the last address seen, or "—" for a device that has never been seen.

## Services cards

**Device table.** Every device with an icon, its status and the [services](devices.md#services) it announces. Tap **Show** to open a device, and **details** for everything a service shares.

![Device table: each device with an icon, status and service labels; the printer is open and shows a tile for each of its six services](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/services-example.png)

*Sample devices.*

This needs the [Flex Table](https://github.com/custom-cards/flex-table-card) card. It works with new installs and with ones upgraded from 1.x.

<details>
<summary><b>Show the code</b></summary>

```yaml
type: custom:flex-table-card
enable_search: true
entities:
  include: ^sensor\.network_scanner(_devices|_inactive_devices)?$
sort_by: order+
css:
  tr td+: 'vertical-align: top; padding-top: 10px; padding-bottom: 10px;'
  th:last-child, td:last-child: 'width: 1%; min-width: 88px; white-space: nowrap; font-size: 13px;'
  '@media (max-width: 600px)': '.tiles { margin-left: -50px; } table { padding: 4px !important; }'
  .dev: 'display: flex; gap: 12px; align-items: flex-start;'
  .pic: >-
    flex: none; width: 38px; height: 38px; border-radius: 50%; display: flex;
    align-items: center; justify-content: center; font-weight: 600; font-size: 16px;
    color: var(--c); background: color-mix(in srgb, var(--c) 20%, transparent);
    --mdc-icon-size: 21px;
  .info: 'flex: 1; min-width: 0; line-height: 1.45;'
  .title: 'font-weight: 600; font-size: 15px;'
  .pill: >-
    display: inline-block; border: 1px solid var(--c); color: var(--c); border-radius: 9px;
    padding: 0 7px; font-size: 10px; font-weight: 500; vertical-align: 1px; margin-left: 4px;
  .new: 'background: #29b6f6; border-color: #29b6f6; color: #fff;'
  .sub: 'font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere;'
  .mono: 'font-family: monospace; font-size: 11px;'
  details summary: 'cursor: pointer; list-style: none;'
  details summary::-webkit-details-marker: 'display: none;'
  .chips: 'display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px;'
  .chip: >-
    display: inline-flex; align-items: center; gap: 5px; font-size: 11px; padding: 2px 9px;
    border-radius: 11px; color: var(--primary-text-color); white-space: nowrap;
    background: color-mix(in srgb, var(--c) 16%, transparent); --mdc-icon-size: 14px;
  .chip ha-icon, .tile ha-icon: 'color: var(--c); flex: none;'
  .arrow: 'color: var(--c); font-size: 11px; padding: 2px 4px;'
  .arrow::before: 'content: "Show ▾";'
  details[open] > summary .arrow::before: 'content: "Hide ▴";'
  .tiles: >-
    display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 250px), 1fr));
    gap: 8px; margin-top: 10px; align-items: start;
  .tile: >-
    border: 1px solid var(--divider-color); border-radius: 10px; padding: 9px 11px;
    min-width: 0; --mdc-icon-size: 18px;
  .tile:has(details[open]): 'grid-column: 1 / -1;'
  .head: 'display: flex; align-items: center; gap: 7px; font-weight: 600; font-size: 13px;'
  .head a: >-
    margin-left: auto; color: var(--primary-color); text-decoration: none;
    font-weight: 500; font-size: 12px;
  .more: 'color: var(--c); font-size: 11px; margin-top: 5px;'
  .kv: >-
    display: grid; grid-template-columns: minmax(70px, max-content) 1fr; gap: 3px 14px;
    margin-top: 7px; max-height: 260px; overflow: auto; font-family: monospace; font-size: 11px;
  .bar: 'position: relative; height: 4px; margin-top: 5px; border-radius: 2px; overflow: hidden; background: #ef535055;'
  .bar i: 'position: absolute; top: 0; bottom: 0; border-radius: 2px; background: #66bb6a;'
  .kv span: 'color: var(--secondary-text-color);'
  .kv b: 'font-weight: 400; overflow-wrap: anywhere;'
columns:
  - id: order
    data: devices
    hidden: true
    modify: >-
      (x.status === 'active' ? '0' : '1') + (x.ip || '999').split('.').map(n
      => n.padStart(3, '0')).join('.')
  - name: Device
    data: devices
    modify: |-
      const h = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
      const sv = x.services || [];
      const brand = x.manufacturer ? x.manufacturer + (x.model ? ' ' + x.model : '') : (x.vendor || 'Unknown');
      const colors = ['#29b6f6', '#ff9800', '#66bb6a', '#ab47bc', '#ec407a', '#26a69a', '#ffca28', '#5c6bc0'];
      const color = colors[[...(x.vendor || x.name)].reduce((n, ch) => (n * 31 + ch.charCodeAt(0)) >>> 0, 7) % 8];
      const heard = sv.map(s => s.name).find(n => !n.includes('@') && /[a-z]{3}/i.test(n));
      const name = x.name !== 'Unknown Device' ? x.name : x.ha_name || heard || x.name;
      const brands = [];
      const words = [
        [/iphone|phone|pixel|galaxy/i, 'cellphone'], [/ipad|tablet/i, 'tablet'], [/macbook|laptop|notebook/i, 'laptop'],
        [/watch/i, 'watch'], [/\btv\b|television|roku/i, 'television'], [/camera|doorbell/i, 'cctv'],
        [/printer/i, 'printer'], [/thermostat/i, 'thermostat'], [/vacuum/i, 'robot-vacuum'],
        [/speaker|homepod|echo|media player/i, 'speaker'], [/plug|outlet/i, 'power-socket-us'],
        [/light|bulb|lamp/i, 'lightbulb'], [/switch/i, 'toggle-switch'], [/router|gateway|access point/i, 'router-wireless'],
        [/\bnas\b/i, 'nas'], [/server/i, 'server'], [/\block\b/i, 'lock'], [/sensor/i, 'gauge'],
        [/desktop|computer|\bpc\b/i, 'desktop-classic']
      ];
      const makers = [
        [/espressif|tuya|shelly/i, 'chip'], [/raspberry/i, 'developer-board'], [/synology|qnap/i, 'nas'],
        [/ubiquiti|tp-link|netgear|cisco|eero|aruba/i, 'router-wireless'], [/brother|epson|canon/i, 'printer'],
        [/sonos|bose/i, 'speaker'], [/apple/i, 'devices'], [/nintendo/i, 'controller']
      ];
      const icons = [
        [/zwave/, 'signal-variant'], [/home-assistant/, 'home-automation'], [/ipp|printer|pdl-/, 'printer'],
        [/scan/, 'scanner'], [/androidtv|amzn|googlecast|airplay/, 'television'], [/sonos|raop|spotify/, 'speaker'],
        [/_nut/, 'power-plug-battery'], [/hue/, 'lightbulb'], [/matter|meshcop/, 'hub'],
        [/esphome|shelly/, 'chip'], [/smb|afp|adisk|sftp/, 'folder-network'], [/plex/, 'play-network'],
        [/ssh/, 'console'], [/rfb/, 'monitor-share'], [/sleep-proxy/, 'sleep'],
        [/companion|apple|workstation/, 'devices'], [/hap/, 'home'], [/http/, 'web']
      ];
      const pick = (list, text) => (list.find(i => i[0].test(text)) || [])[1];
      const mdi = n => '<ha-icon icon="mdi:' + n + '"></ha-icon>';
      const rank = s => icons.findIndex(i => i[0].test(s.type));
      const icon = s => mdi(pick(icons, s.type) || 'lan-connect');
      const main = sv.filter(s => rank(s) >= 0).sort((a, b) => rank(a) - rank(b))[0];
      const pic = pick(brands, brand + ' ' + x.vendor) || pick(words, x.type) || pick(words, name) || pick(words, x.kind || '')
        || (main && pick(icons, main.type)) || pick(makers, brand + ' ' + x.vendor);
      const fold = (key, summary, body) => '<details data-k="' + h(key) + '"'
        + (window.nsOpen && window.nsOpen.has(key) ? ' open' : '')
        + ' ontoggle="(window.nsOpen = window.nsOpen || new Set())[this.open ? \'add\' : \'delete\'](this.dataset.k)">'
        + '<summary>' + summary + '</summary>' + body + '</details>';
      const link = s => /^_https?\._tcp$/.test(s.type) && x.ip
        ? '<a target="_blank" rel="noreferrer" href="' + (s.type === '_https._tcp' ? 'https' : 'http') + '://' + h(x.ip) + ':' + Number(s.port) + '">Open ↗</a>' : '';
      const tile = (s, i) => {
        const kv = Object.entries(s.details);
        const v6 = s.addresses.filter(a => a !== x.ip);
        const rows = [['type', s.type], ...(v6.length ? [['other addresses', v6.join(', ')]] : []), ...kv];
        return '<div class="tile"><div class="head">' + icon(s) + h(s.label) + link(s) + '</div>'
          + '<div class="sub">' + h(s.name) + '</div>'
          + '<div class="sub mono">' + h(s.host) + ':' + h(s.port) + '</div>'
          + fold(x.mac + s.type + i, '<div class="more">' + rows.length + ' details</div>',
            '<div class="kv">' + rows.map(([k, v]) => '<span>' + h(k) + '</span><b>' + (v === null || v === '' ? '–' : h(v)) + '</b>').join('') + '</div>')
          + '</div>';
      };
      const chips = [...new Map(sv.map(s => [s.label, s])).values()];
      '<div class="dev" style="--c:' + color + '"><div class="pic">'
        + (pic ? mdi(pic) : h(((brand !== 'Unknown' ? brand : x.name)[0] || '?').toUpperCase()))
        + '</div><div class="info"><span class="title">' + h(name) + '</span>'
        + (x.first_seen && Date.now() - new Date(x.first_seen) < 864e5 ? '<span class="pill new">NEW</span>' : '')
        + (x.type && x.type !== 'Unknown Device' ? '<span class="pill">' + h(x.type) + '</span>' : '')
        + '<div class="sub">' + (x.ip || 'no IP yet') + ' · ' + h(brand) + '</div>'
        + (x.vendor && x.vendor !== brand ? '<div class="sub">' + h(x.vendor) + '</div>' : '')
        + (x.mac ? '<div class="sub mono">' + x.mac + '</div>' : '')
        + (sv.length ? fold(x.mac, '<div class="chips">' + chips.map(s => '<span class="chip">' + icon(s) + h(s.label) + '</span>').join('')
          + '<span class="arrow"></span></div>', '<div class="tiles">' + sv.map(tile).join('') + '</div>') : '')
        + '</div></div>'
  - name: Status
    data: devices
    modify: |-
      const ago = t => {
        const m = Math.round((Date.now() - new Date(t)) / 60000);
        return m < 1 ? 'just now' : m < 60 ? m + ' min' : m < 1440 ? Math.floor(m / 60) + ' h' : Math.floor(m / 1440) + ' d';
      };
      const seen = t => 'Seen ' + ago(t) + (ago(t) === 'just now' ? '' : ' ago');
      const [color, text] = x.status !== 'active' ? ['#ef5350', x.last_seen ? seen(x.last_seen) : 'Never seen']
        : x.in_latest_scan === false ? ['#ffa726', seen(x.last_seen)]
        : ['#66bb6a', 'Online' + (x.online_since ? ' · ' + ago(x.online_since) : '')];
      const start = Date.now() - 864e5;
      const at = t => Math.min(100, Math.max(0, (new Date(t) - start) / 864e3));
      const periods = x.online_periods || [];
      '<span style="color:' + color + '">● ' + text + '</span>'
        + (x.response_time != null ? '<div class="sub">' + x.response_time + ' ms</div>' : '')
        + '<div class="bar">' + periods.map(([a, b], i) => {
          const end = i === periods.length - 1 && x.status === 'active' ? 100 : at(b);
          return '<i style="left:' + at(a) + '%;width:' + Math.max(end - at(a), 0.5) + '%"></i>';
        }).join('') + '</div>'
```

</details>

- **Icons** are the generic ones Home Assistant includes ([Material Design Icons](https://pictogrammers.com/library/mdi/)). A device's icon comes from the type you gave it, its name, its kind in Home Assistant, its services, then its vendor. With no match it shows a letter. To change one, edit the `words`, `makers` or `icons` lists.
- **Names:** an unknown device shows its Home Assistant name, or else the name it announces.
- **Open** appears on web page services and goes to the device's own page.
- Devices you've opened stay open when a new scan comes in, until you reload the page.
- **Search** covers services too, so `airplay` finds every device that has it.

## Other services cards

**Everything, by device.** Tap a device to open it. It needs no custom cards:

```yaml
type: markdown
title: Services
content: |
  {% for device in state_attr('sensor.network_scanner_devices', 'devices') or [] if device.services %}
  <details>
  <summary><b>{{ (device.name if device.name != 'Unknown Device' else device.services[0].name) | e }}</b> · {{ device.ip }} · {{ device.services | map(attribute='label') | unique | join(', ') | e }}</summary>
  <ul>
  {% for service in device.services %}
  <li><b>{{ service.label | e }}</b>: {{ service.name | e }}<br>{{ service.host | e }}, port {{ service.port }} ({{ service.type | e }})
  {% for key, value in service.details.items() %}<br><code>{{ key | e }}{{ ' = ' ~ value | e if value is not none }}</code>{% endfor %}</li>
  {% endfor %}
  </ul>
  </details>
  {% else %}
  No services found.
  {% endfor %}
```

**On the [compact table](#compact-layout-for-phones).** To add a line of services there, put this in the **Details** column, just before the line that starts with `+ '<br><small style="color:'`:

```yaml
      + (x.services.length ? '<br><small>' + [...new Set(x.services.map(s => s.label))].join(' · ').replace(/</g, '&lt;') + '</small>' : '')
```

## Activity card

A timeline of new, returning and departed devices, by day. It also needs the [Flex Table](https://github.com/custom-cards/flex-table-card) card.

![Activity timeline: devices marked Back, New or Left, grouped under Today, Yesterday and earlier dates](https://raw.githubusercontent.com/parvez/network_scanner/main/docs/images/activity-example.png)

*Sample devices.*

<details>
<summary><b>Show the code</b></summary>

```yaml
type: custom:flex-table-card
title: Activity
entities:
  include: ^sensor\.network_scanner_last_activity$
css:
  ha-card > div: 'max-height: 460px; overflow-y: auto;'
  thead: 'display: none;'
  table: 'width: 100%; padding: 0 16px 12px; border-spacing: 0;'
  tr td: 'padding: 0;'
  tbody tr:nth-child(odd): 'background: none;'
  .day: 'font-weight: 500; font-size: 14px; padding: 12px 0 8px;'
  .row: 'display: flex; gap: 14px; position: relative;'
  .row::before: >-
    content: ""; position: absolute; left: 4px; top: 24px; bottom: -8px; width: 2px;
    background: var(--divider-color);
  .row.last::before: 'display: none;'
  .dot: >-
    flex: none; width: 10px; height: 10px; border-radius: 50%; margin-top: 13px;
    background: var(--c); z-index: 1;
  .line: >-
    flex: 1; min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr) auto;
    gap: 3px 12px; padding: 9px 0; border-bottom: 1px solid var(--divider-color);
  .row.last .line: 'border-bottom: none;'
  .who, .what: 'font-size: 14px; overflow-wrap: anywhere;'
  .who: 'font-weight: 500;'
  .what: 'text-align: right; color: var(--c);'
  .sub: 'font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere;'
  .sub.when: 'text-align: right; white-space: nowrap;'
  .none: 'padding: 12px 0; color: var(--secondary-text-color);'
columns:
  - name: Activity
    attr: entries
    modify: |-
      const h = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
      const looks = { new: ['#29b6f6', 'New'], back: ['#66bb6a', 'Back'], left: ['#9e9e9e', 'Left'] };
      const span = s => s >= 86400 ? Math.floor(s / 86400) + ' d' : s >= 3600 ? Math.floor(s / 3600) + ' h' : Math.floor(s / 60) + ' min';
      const midnight = d => new Date(d.getFullYear(), d.getMonth(), d.getDate());
      const heading = d => {
        const days = Math.round((midnight(new Date()) - midnight(d)) / 864e5);
        const date = d.toLocaleDateString([], { year: 'numeric', month: 'long', day: 'numeric' });
        return (days === 0 ? 'Today · ' : days === 1 ? 'Yesterday · ' : '') + date;
      };
      const list = (Array.isArray(x) ? x : []).slice(0, 30).map(e => ({ ...e, at: new Date(e.time) }));
      const day = i => list[i] && midnight(list[i].at).getTime();
      list.map((e, i) => {
        const vendor = e.vendor && e.vendor !== 'Unknown' ? e.vendor : '';
        const known = e.name !== 'Unknown Device';
        const who = known ? e.name : e.hostname || vendor || e.mac;
        const sub = [e.away ? 'Away ' + span(e.away) : '', e.ip, vendor !== who ? vendor : ''].filter(Boolean).join(' · ');
        const [color, what] = looks[e.event] || ['#9e9e9e', e.event];
        return (day(i) !== day(i - 1) ? '<div class="day">' + heading(e.at) + '</div>' : '')
          + '<div class="row' + (day(i) !== day(i + 1) ? ' last' : '') + '" style="--c:' + color + '"><span class="dot"></span><div class="line">'
          + '<span class="who">' + h(who) + '</span><span class="what">' + h(what) + '</span>'
          + '<span class="sub">' + h(sub) + '</span><span class="sub when">' + e.at.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) + '</span>'
          + '</div></div>';
      }).join('') || '<div class="none">Nothing yet.</div>'
```

</details>

Without custom cards, use a plain list:

```yaml
type: markdown
title: Activity
content: |
  {% for e in (state_attr('sensor.network_scanner_last_activity', 'entries') or [])[:15] -%}
  - **{{ e.name if e.name != 'Unknown Device' else (e.vendor if e.vendor not in ['', 'Unknown'] else e.mac) }}** {{ {'new': 'joined for the first time', 'back': 'is back', 'left': 'left'}[e.event] }}
    {%- if e.event == 'back' %} after {{ (e.away // 86400) ~ ' d' if e.away >= 86400 else (e.away // 3600) ~ ' h' if e.away >= 3600 else (e.away // 60) ~ ' min' }}{% endif %} · {{ time_since(as_datetime(e.time)) }} ago
  {% else -%}
  Nothing yet.
  {% endfor %}
```

It shows, for example, *Living room TV is back after 3 d · 5 minutes ago*. The [Logbook card](https://www.home-assistant.io/dashboards/logbook/) shows the trackers' comings and goings too.

## Presence history

Home Assistant's [History graph card](https://www.home-assistant.io/dashboards/history-graph/) draws a timeline of when each named device was home:

```yaml
type: history-graph
title: On the network
hours_to_show: 24
entities:
  - device_tracker.brother_printer
```

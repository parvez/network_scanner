/**
 * Dashboard cards for the Network Scanner integration.
 *
 * Plain JavaScript with no build step. The integration loads this file into
 * Home Assistant's frontend by itself; nothing has to be added as a resource.
 */

const DOCS = "https://github.com/parvez/network_scanner#dashboard-cards";
const DAY = 86400000;
const GREEN = "#4caf50";
const AMBER = "#ffa726";
const RED = "#ef5350";
const BLUE = "#29b6f6";
const GRAY = "#9e9e9e";

/* ---------- Texts ---------- */

// To add a language, copy the "en" block and translate the values. Keep the
// {placeholders}. Texts with several forms use the plural forms of the language:
// https://developer.mozilla.org/docs/Web/JavaScript/Reference/Global_Objects/Intl/PluralRules
// A missing text is shown in English. This block must stay valid JSON.
const TEXTS = {
  "en": {
    "active": "Active",
    "inactive": "Inactive",
    "scan": "Scan",
    "devices": { "one": "{count} device", "other": "{count} devices" },
    "unavailable": "Unavailable",
    "scanning": "Scanning…",
    "no_scan": "No scan yet",
    "just_now": "just now",
    "ago": "{duration} ago",
    "minutes": "{count} min",
    "hours": "{count} h",
    "days": "{count} d",
    "milliseconds": "{count} ms",
    "device_list": "Devices",
    "search": "Search",
    "search_devices": "Search devices",
    "no_active_match": "No active device matches your search.",
    "no_inactive_match": "No inactive device matches your search.",
    "no_active": "No active devices.",
    "no_inactive": "No inactive devices.",
    "not_set_up": "Network Scanner isn't set up yet, or its sensors are disabled.",
    "waiting": "Waiting for a scan to finish. If this stays, check Network Scanner under Settings > Devices & services.",
    "unknown_device": "Unknown Device",
    "company_number": "Company {id}",
    "unknown_vendor": "Unknown",
    "new_badge": "NEW",
    "no_ip": "No IP address yet",
    "online": "Online",
    "online_for": "Online · {duration}",
    "seen": "Seen {ago}",
    "never_seen": "Never seen",
    "uptime": "Online {percent}% of the last 24 hours",
    "show": "Show",
    "hide": "Hide",
    "open": "Open",
    "details": { "one": "{count} detail", "other": "{count} details" },
    "type": "type",
    "other_addresses": "other addresses",
    "name": "Name",
    "name_it": "Name it",
    "save": "Save",
    "saving": "Saving…",
    "cancel": "Cancel",
    "ignore": "Ignore",
    "ignore_question": "Hide this device from the lists, alerts and activity? You can undo this under Configure > Settings.",
    "ignore_it": "Ignore it",
    "ignoring": "Ignoring…",
    "bad_name": "Enter a name without a semicolon (;).",
    "failed": "That didn't work. Try again.",
    "event_new": "New",
    "event_back": "Back",
    "event_left": "Left",
    "event_here": "Already here",
    "stayed": "Here for {duration}",
    "older": "Show older",
    "away": "Away {duration}",
    "today": "Today",
    "yesterday": "Yesterday",
    "nothing_yet": "Nothing yet.",
    "activity": "Activity",
    "invalid_config": "Invalid configuration",
    "not_a_number": "{option} must be a number",
    "label_title": "Title",
    "label_default_tab": "First tab",
    "label_max_height": "Maximum height of the list",
    "label_show_tabs": "Show the tabs",
    "label_show_search": "Show the search box",
    "label_show_actions": "Name and ignore unknown devices",
    "label_max_events": "Number of events",
    "label_network": "Network",
    "help_max_height": "The list scrolls when it's taller. 0 for no limit.",
    "help_show_tabs": "You can hide them if you use the Network Scanner tiles, which switch this list too.",
    "help_show_actions": "Adds buttons to unknown devices. Only administrators see them.",
    "help_max_events": "Network Scanner keeps the newest 50.",
    "help_log_events": "Administrators can show older ones with a button, up to the newest 5,000.",
    "help_network": "Leave empty for every network you scan.",
    "summary_card": "Network Scanner: Tiles",
    "summary_card_about": "Active and inactive device counts, and a button to scan now.",
    "devices_card": "Network Scanner: Devices",
    "devices_card_about": "Your devices with their status and services, in active and inactive tabs.",
    "activity_card": "Network Scanner: Activity",
    "activity_card_about": "A timeline of new, returning and departed devices.",
    "bluetooth_card": "Network Scanner: Bluetooth",
    "bluetooth_card_about": "Bluetooth devices nearby, live, with what they are and who makes them.",
    "bluetooth_activity_card": "Network Scanner: Bluetooth Activity",
    "bluetooth_activity_card_about": "A timeline of Bluetooth devices that came and went, and how many there were.",
    "bluetooth_activity": "Bluetooth activity",
    "bluetooth_tracking_off": "Turn on Bluetooth tracking under Settings > Devices & services > Network Scanner > Configure > Bluetooth.",
    "bluetooth_ignore_question": "Hide this device from the lists and activity? You can undo this under Configure > Bluetooth.",
    "bluetooth": "Bluetooth",
    "bluetooth_admin": "Only administrators can see Bluetooth devices.",
    "bluetooth_missing": "Bluetooth isn't set up in Home Assistant. Add it under Settings > Devices & services.",
    "bluetooth_waiting": "Listening for Bluetooth devices…",
    "bluetooth_no_match": "No device matches your search.",
    "macwho_missing": "Install macwho to see what these devices are and who makes them.",
    "macwho_old": "Update macwho to 0.6.0 or later to see what these devices are.",
    "macwho_failed": "macwho isn't working, so some names are missing. Home Assistant's log says why.",
    "macwho_how": "How to install it",
    "likely": "{text} (likely)",
    "signal": "{count} dBm",
    "fact_address": "Address",
    "fact_company": "Company ID {id}",
    "fact_service": "Service {id}",
    "fact_from_address": "Address registered to",
    "fact_data": "Data {id}",
    "fact_raw": "Raw packet",
    "fact_packet": "What the packet says",
    "fact_adapter": "Seen by",
    "fact_address_type": "Address type",
    "fact_power": "Transmit power",
    "fact_services": "Private services",
    "fact_seen": "Last seen",
    "fact_signal": "Signal",
    "address_public": "Public, always the same",
    "address_changes": "Random, changes regularly",
    "address_temporary": "Random, temporary",
    "address_random": "Random",
    "address_may_change": "This address may change. If it does, the name stops working.",
    "address_unknown": "Not known",
    "label_group": "Group devices of the same kind",
    "label_min_signal": "Weakest signal to show",
    "help_min_signal": "For example -85 to leave out devices that are far away. Leave empty for all."
  },
  "ru": {
    "active": "Активные",
    "inactive": "Неактивные",
    "scan": "Сканер",
    "devices": {
      "one": "{count} устройство", "few": "{count} устройства", "many": "{count} устройств", "other": "{count} устройства"
    },
    "unavailable": "Недоступно",
    "scanning": "Сканирование…",
    "no_scan": "Ещё не было",
    "just_now": "только что",
    "ago": "{duration} назад",
    "minutes": "{count} мин",
    "hours": "{count} ч",
    "days": "{count} д",
    "milliseconds": "{count} мс",
    "device_list": "Устройства",
    "search": "Поиск",
    "search_devices": "Поиск устройств",
    "no_active_match": "Нет активных устройств, соответствующих запросу.",
    "no_inactive_match": "Нет неактивных устройств, соответствующих запросу.",
    "no_active": "Нет активных устройств.",
    "no_inactive": "Нет неактивных устройств.",
    "not_set_up": "Network Scanner ещё не настроен, или его датчики отключены.",
    "waiting": "Ожидание завершения сканирования. Если это сообщение не исчезает, проверьте Network Scanner в разделе «Настройки > Устройства и службы».",
    "unknown_device": "Неизвестное устройство",
    "company_number": "Компания {id}",
    "unknown_vendor": "Неизвестно",
    "new_badge": "НОВОЕ",
    "no_ip": "IP-адреса пока нет",
    "online": "В сети",
    "online_for": "В сети · {duration}",
    "seen": "Замечено {ago}",
    "never_seen": "Не замечено",
    "uptime": "В сети {percent}% времени за последние 24 часа",
    "show": "Показать",
    "hide": "Скрыть",
    "open": "Открыть",
    "details": {
      "one": "{count} параметр", "few": "{count} параметра", "many": "{count} параметров", "other": "{count} параметра"
    },
    "type": "тип",
    "other_addresses": "другие адреса",
    "name": "Название",
    "name_it": "Назвать",
    "save": "Сохранить",
    "saving": "Сохранение…",
    "cancel": "Отмена",
    "ignore": "Игнорировать",
    "ignore_question": "Скрыть это устройство из списков, уведомлений и активности? Это можно отменить в разделе «Настроить > Настройки».",
    "ignore_it": "Игнорировать",
    "ignoring": "Сохранение…",
    "bad_name": "Введите название без точки с запятой (;).",
    "failed": "Не получилось. Попробуйте ещё раз.",
    "event_new": "Новое",
    "event_back": "Вернулось",
    "event_left": "Отключилось",
    "event_here": "Уже здесь",
    "stayed": "Здесь {duration}",
    "older": "Показать более ранние",
    "away": "Не в сети {duration}",
    "today": "Сегодня",
    "yesterday": "Вчера",
    "nothing_yet": "Пока ничего нет.",
    "activity": "Активность",
    "invalid_config": "Неверная конфигурация",
    "not_a_number": "Значение {option} должно быть числом",
    "label_title": "Заголовок",
    "label_default_tab": "Первая вкладка",
    "label_max_height": "Максимальная высота списка",
    "label_show_tabs": "Показывать вкладки",
    "label_show_search": "Показывать поле поиска",
    "label_show_actions": "Называть и игнорировать неизвестные устройства",
    "label_max_events": "Количество событий",
    "label_network": "Сеть",
    "help_max_height": "Более длинный список прокручивается. 0 — без ограничения.",
    "help_show_tabs": "Их можно скрыть, если вы используете плитки Network Scanner: они тоже переключают этот список.",
    "help_show_actions": "Добавляет кнопки к неизвестным устройствам. Их видят только администраторы.",
    "help_max_events": "Network Scanner хранит последние 50.",
    "help_log_events": "Администраторы могут показать более ранние с помощью кнопки: хранятся последние 5000.",
    "help_network": "Оставьте пустым, чтобы показывать все сканируемые сети.",
    "summary_card": "Network Scanner: Плитки",
    "summary_card_about": "Количество активных и неактивных устройств и кнопка сканирования.",
    "devices_card": "Network Scanner: Устройства",
    "devices_card_about": "Ваши устройства, их состояние и службы на вкладках активных и неактивных.",
    "activity_card": "Network Scanner: Активность",
    "activity_card_about": "Хронология новых, вернувшихся и отключившихся устройств.",
    "bluetooth_card": "Network Scanner: Bluetooth",
    "bluetooth_card_about": "Устройства Bluetooth поблизости в реальном времени: что это и кто их производит.",
    "bluetooth_activity_card": "Network Scanner: Активность Bluetooth",
    "bluetooth_activity_card_about": "Хронология появления и исчезновения устройств Bluetooth и их количества.",
    "bluetooth_activity": "Активность Bluetooth",
    "bluetooth_tracking_off": "Включите отслеживание Bluetooth в разделе «Настройки > Устройства и службы > Network Scanner > Настроить > Bluetooth».",
    "bluetooth_ignore_question": "Скрыть это устройство из списков и активности? Это можно отменить в разделе «Настроить > Bluetooth».",
    "bluetooth": "Bluetooth",
    "bluetooth_admin": "Устройства Bluetooth видят только администраторы.",
    "bluetooth_missing": "Bluetooth не настроен в Home Assistant. Добавьте его в разделе «Настройки > Устройства и службы».",
    "bluetooth_waiting": "Поиск устройств Bluetooth…",
    "bluetooth_no_match": "Нет устройств, соответствующих запросу.",
    "macwho_missing": "Установите macwho, чтобы видеть, что это за устройства и кто их производит.",
    "macwho_old": "Обновите macwho до версии 0.6.0 или новее, чтобы видеть, что это за устройства.",
    "macwho_failed": "macwho не работает, поэтому некоторых названий нет. Причина указана в журнале Home Assistant.",
    "macwho_how": "Как установить",
    "likely": "{text} (вероятно)",
    "signal": "{count} дБм",
    "fact_address": "Адрес",
    "fact_company": "Код компании {id}",
    "fact_service": "Служба {id}",
    "fact_from_address": "Адрес зарегистрирован на",
    "fact_data": "Данные {id}",
    "fact_raw": "Исходный пакет",
    "fact_packet": "Что в пакете",
    "fact_adapter": "Кем замечено",
    "fact_address_type": "Тип адреса",
    "fact_power": "Мощность передачи",
    "fact_services": "Собственные службы",
    "fact_seen": "Последний раз",
    "fact_signal": "Сигнал",
    "address_public": "Публичный, не меняется",
    "address_changes": "Случайный, регулярно меняется",
    "address_temporary": "Случайный, временный",
    "address_random": "Случайный",
    "address_may_change": "Этот адрес может измениться. Тогда название перестанет работать.",
    "address_unknown": "Неизвестно",
    "label_group": "Группировать одинаковые устройства",
    "label_min_signal": "Самый слабый сигнал для показа",
    "help_min_signal": "Например, -85, чтобы скрыть далёкие устройства. Оставьте пустым, чтобы показывать все."
  },
  "de": {
    "active": "Aktiv",
    "inactive": "Inaktiv",
    "scan": "Scan",
    "devices": { "one": "{count} Gerät", "other": "{count} Geräte" },
    "unavailable": "Nicht verfügbar",
    "scanning": "Scan läuft…",
    "no_scan": "Noch kein Scan",
    "just_now": "gerade eben",
    "ago": "vor {duration}",
    "minutes": "{count} min",
    "hours": "{count} h",
    "days": "{count} d",
    "milliseconds": "{count} ms",
    "device_list": "Geräte",
    "search": "Suchen",
    "search_devices": "Geräte suchen",
    "no_active_match": "Kein aktives Gerät entspricht deiner Suche.",
    "no_inactive_match": "Kein inaktives Gerät entspricht deiner Suche.",
    "no_active": "Keine aktiven Geräte.",
    "no_inactive": "Keine inaktiven Geräte.",
    "not_set_up": "Network Scanner ist noch nicht eingerichtet oder seine Sensoren sind deaktiviert.",
    "waiting": "Warten auf das Ende eines Scans. Falls diese Meldung bleibt, prüfe Network Scanner unter Einstellungen > Geräte & Dienste.",
    "unknown_device": "Unbekanntes Gerät",
    "company_number": "Hersteller {id}",
    "unknown_vendor": "Unbekannt",
    "new_badge": "NEU",
    "no_ip": "Noch keine IP-Adresse",
    "online": "Online",
    "online_for": "Online · {duration}",
    "seen": "Gesehen {ago}",
    "never_seen": "Nie gesehen",
    "uptime": "In den letzten 24 Stunden zu {percent} % online",
    "show": "Anzeigen",
    "hide": "Ausblenden",
    "open": "Öffnen",
    "details": { "one": "{count} Detail", "other": "{count} Details" },
    "type": "Typ",
    "other_addresses": "weitere Adressen",
    "name": "Name",
    "name_it": "Benennen",
    "save": "Speichern",
    "saving": "Wird gespeichert…",
    "cancel": "Abbrechen",
    "ignore": "Ignorieren",
    "ignore_question": "Dieses Gerät in Listen, Meldungen und Aktivitäten ausblenden? Du kannst das unter Konfigurieren > Einstellungen rückgängig machen.",
    "ignore_it": "Ignorieren",
    "ignoring": "Wird ausgeblendet…",
    "bad_name": "Gib einen Namen ohne Semikolon (;) ein.",
    "failed": "Das hat nicht funktioniert. Versuche es erneut.",
    "event_new": "Neu",
    "event_back": "Zurück",
    "event_left": "Weg",
    "event_here": "Schon da",
    "stayed": "{duration} da",
    "older": "Ältere anzeigen",
    "away": "Abwesend: {duration}",
    "today": "Heute",
    "yesterday": "Gestern",
    "nothing_yet": "Noch nichts vorhanden.",
    "activity": "Aktivität",
    "invalid_config": "Ungültige Konfiguration",
    "not_a_number": "{option} muss eine Zahl sein",
    "label_title": "Titel",
    "label_default_tab": "Erster Reiter",
    "label_max_height": "Maximale Höhe der Liste",
    "label_show_tabs": "Reiter anzeigen",
    "label_show_search": "Suchfeld anzeigen",
    "label_show_actions": "Unbekannte Geräte benennen und ignorieren",
    "label_max_events": "Anzahl der Ereignisse",
    "label_network": "Netzwerk",
    "help_max_height": "Ist die Liste länger, lässt sie sich scrollen. 0 für keine Begrenzung.",
    "help_show_tabs": "Du kannst sie ausblenden, wenn du die Kacheln von Network Scanner verwendest. Diese schalten die Liste ebenfalls um.",
    "help_show_actions": "Fügt unbekannten Geräten Schaltflächen hinzu. Nur Administratoren sehen sie.",
    "help_max_events": "Network Scanner speichert die neuesten 50.",
    "help_log_events": "Administratoren können mit einer Schaltfläche ältere anzeigen, bis zu den neuesten 5.000.",
    "help_network": "Leer lassen, um alle gescannten Netzwerke anzuzeigen.",
    "summary_card": "Network Scanner: Kacheln",
    "summary_card_about": "Anzahl der aktiven und inaktiven Geräte und eine Schaltfläche, um sofort zu scannen.",
    "devices_card": "Network Scanner: Geräte",
    "devices_card_about": "Deine Geräte mit Status und Diensten, aufgeteilt in die Reiter „Aktiv“ und „Inaktiv“.",
    "activity_card": "Network Scanner: Aktivität",
    "activity_card_about": "Eine Zeitleiste neuer, zurückgekehrter und nicht mehr verbundener Geräte.",
    "bluetooth_card": "Network Scanner: Bluetooth",
    "bluetooth_card_about": "Bluetooth-Geräte in der Nähe, live, mit Geräteart und Hersteller.",
    "bluetooth_activity_card": "Network Scanner: Bluetooth-Aktivität",
    "bluetooth_activity_card_about": "Eine Zeitleiste der Bluetooth-Geräte, die gekommen und gegangen sind, und wie viele es waren.",
    "bluetooth_activity": "Bluetooth-Aktivität",
    "bluetooth_tracking_off": "Schalte die Bluetooth-Verfolgung unter Einstellungen > Geräte & Dienste > Network Scanner > Konfigurieren > Bluetooth ein.",
    "bluetooth_ignore_question": "Dieses Gerät in Listen und Aktivitäten ausblenden? Du kannst das unter Konfigurieren > Bluetooth rückgängig machen.",
    "bluetooth": "Bluetooth",
    "bluetooth_admin": "Nur Administratoren können Bluetooth-Geräte sehen.",
    "bluetooth_missing": "Bluetooth ist in Home Assistant nicht eingerichtet. Füge es unter Einstellungen > Geräte & Dienste hinzu.",
    "bluetooth_waiting": "Suche nach Bluetooth-Geräten…",
    "bluetooth_no_match": "Kein Gerät entspricht deiner Suche.",
    "macwho_missing": "Installiere macwho, um zu sehen, was das für Geräte sind und wer sie herstellt.",
    "macwho_old": "Aktualisiere macwho auf 0.6.0 oder neuer, um zu sehen, was das für Geräte sind.",
    "macwho_failed": "macwho funktioniert nicht, deshalb fehlen einige Namen. Der Grund steht im Protokoll von Home Assistant.",
    "macwho_how": "So wird es installiert",
    "likely": "{text} (wahrscheinlich)",
    "signal": "{count} dBm",
    "fact_address": "Adresse",
    "fact_company": "Hersteller-ID {id}",
    "fact_service": "Dienst {id}",
    "fact_from_address": "Adresse registriert auf",
    "fact_data": "Daten {id}",
    "fact_raw": "Rohpaket",
    "fact_packet": "Was im Paket steht",
    "fact_adapter": "Empfangen durch",
    "fact_address_type": "Adresstyp",
    "fact_power": "Sendeleistung",
    "fact_services": "Eigene Dienste",
    "fact_seen": "Zuletzt gesehen",
    "fact_signal": "Signal",
    "address_public": "Öffentlich, bleibt gleich",
    "address_changes": "Zufällig, wechselt regelmäßig",
    "address_temporary": "Zufällig, vorübergehend",
    "address_random": "Zufällig",
    "address_may_change": "Diese Adresse kann sich ändern. Dann funktioniert der Name nicht mehr.",
    "address_unknown": "Nicht bekannt",
    "label_group": "Geräte gleicher Art gruppieren",
    "label_min_signal": "Schwächstes angezeigtes Signal",
    "help_min_signal": "Zum Beispiel -85, um weit entfernte Geräte auszublenden. Leer lassen, um alle anzuzeigen."
  }
};

// Names of the services devices announce. They arrive in English (see _LABELS
// in mdns.py), so only the ones that differ are listed. Also valid JSON.
const SERVICE_NAMES = {
  "ru": {
    "_adisk._tcp": "Диск Time Machine",
    "_afpovertcp._tcp": "Общий доступ к файлам (AFP)",
    "_androidtvremote2._tcp": "Пульт Android TV",
    "_apple-mobdev2._tcp": "Мобильное устройство Apple",
    "_http._tcp": "Веб-страница",
    "_https._tcp": "Веб-страница (HTTPS)",
    "_ipp._tcp": "Принтер (IPP)",
    "_ipps._tcp": "Принтер (IPPS)",
    "_matterc._udp": "Matter (готово к подключению)",
    "_meshcop._udp": "Пограничный маршрутизатор Thread",
    "_pdl-datastream._tcp": "Принтер (прямая печать)",
    "_printer._tcp": "Принтер (LPR)",
    "_raop._tcp": "Аудио AirPlay",
    "_rfb._tcp": "Общий экран (VNC)",
    "_scanner._tcp": "Сканер",
    "_sftp-ssh._tcp": "Передача файлов (SFTP)",
    "_smb._tcp": "Общий доступ к файлам (SMB)",
    "_uscan._tcp": "Сканер (AirScan)",
    "_uscans._tcp": "Сканер (AirScan, защищённый)",
    "_workstation._tcp": "Компьютер",
    "_zwave-js-server._tcp": "Сервер Z-Wave JS"
  },
  "de": {
    "_adisk._tcp": "Time-Machine-Laufwerk",
    "_afpovertcp._tcp": "Dateifreigabe (AFP)",
    "_androidtvremote2._tcp": "Android-TV-Fernbedienung",
    "_apple-mobdev2._tcp": "Apple-Mobilgerät",
    "_http._tcp": "Webseite",
    "_https._tcp": "Webseite (HTTPS)",
    "_ipp._tcp": "Drucker (IPP)",
    "_ipps._tcp": "Drucker (IPPS)",
    "_matterc._udp": "Matter (bereit zum Koppeln)",
    "_meshcop._udp": "Thread-Border-Router",
    "_pdl-datastream._tcp": "Drucker (Direktdruck)",
    "_printer._tcp": "Drucker (LPR)",
    "_raop._tcp": "AirPlay-Audio",
    "_rfb._tcp": "Bildschirmfreigabe (VNC)",
    "_scanner._tcp": "Scanner",
    "_sftp-ssh._tcp": "Dateiübertragung (SFTP)",
    "_smb._tcp": "Dateifreigabe (SMB)",
    "_uscan._tcp": "Scanner (AirScan)",
    "_uscans._tcp": "Scanner (AirScan, verschlüsselt)",
    "_workstation._tcp": "Computer",
    "_zwave-js-server._tcp": "Z-Wave-JS-Server"
  }
};

// What macwho says about Bluetooth devices. It arrives in English, so only the
// texts that differ are listed. A new one shows in English. Also valid JSON.
const MACWHO_TEXTS = {
  "ru": {
    "Owner nearby": "Владелец рядом",
    "Away from its owner": "Вдали от владельца",
    "Just left its owner": "Только что покинул владельца",
    "On": "Включено",
    "On standby": "В режиме ожидания",
    "Off": "Выключено",
    "Encrypted": "Зашифровано",
    "Looking for a hotspot": "Ищет точку доступа",
    "Offers a hotspot": "Раздаёт интернет",
    "Ready to be set up": "Готово к настройке",
    "Battery and temperature": "Батарея и температура",
    "Changing ID": "Меняющийся идентификатор",
    "ID": "Идентификатор",
    "Link": "Ссылка",
    "Hotspot": "Точка доступа",
    "Unwanted tracking detection": "Обнаружение слежки",
    "AirPods or Beats": "AirPods или Beats",
    "Android device": "Устройство Android",
    "Apple device": "Устройство Apple",
    "BTHome device": "Устройство BTHome",
    "Eddystone beacon": "Маячок Eddystone",
    "Find Hub device": "Устройство Find Hub",
    "Find My accessory": "Аксессуар Find My",
    "Linux device": "Устройство Linux",
    "Matter device": "Устройство Matter",
    "Fitness machine": "Тренажёр",
    "Treadmill": "Беговая дорожка",
    "Cross trainer": "Эллиптический тренажёр",
    "Exercise bike": "Велотренажёр",
    "Rowing machine": "Гребной тренажёр",
    "Stair climber": "Тренажёр-лестница",
    "Step climber": "Степпер",
    "HomeKit accessory": "Аксессуар HomeKit",
    "HomeKit air conditioner": "Кондиционер HomeKit",
    "HomeKit air purifier": "Очиститель воздуха HomeKit",
    "HomeKit bridge": "Мост HomeKit",
    "HomeKit button": "Кнопка HomeKit",
    "HomeKit camera": "Камера HomeKit",
    "HomeKit dehumidifier": "Осушитель воздуха HomeKit",
    "HomeKit door": "Дверь HomeKit",
    "HomeKit fan": "Вентилятор HomeKit",
    "HomeKit faucet": "Кран HomeKit",
    "HomeKit garage door opener": "Привод гаражных ворот HomeKit",
    "HomeKit heater": "Обогреватель HomeKit",
    "HomeKit humidifier": "Увлажнитель воздуха HomeKit",
    "HomeKit light": "Светильник HomeKit",
    "HomeKit lock": "Замок HomeKit",
    "HomeKit outlet": "Розетка HomeKit",
    "HomeKit range extender": "Повторитель HomeKit",
    "HomeKit security system": "Охранная система HomeKit",
    "HomeKit sensor": "Датчик HomeKit",
    "HomeKit shower": "Душ HomeKit",
    "HomeKit sprinkler": "Система полива HomeKit",
    "HomeKit switch": "Выключатель HomeKit",
    "HomeKit thermostat": "Термостат HomeKit",
    "HomeKit window": "Окно HomeKit",
    "HomeKit window covering": "Шторы HomeKit",
    "Samsung TV": "Телевизор Samsung",
    "Samsung audio device": "Аудиоустройство Samsung",
    "Samsung device": "Устройство Samsung",
    "Samsung fridge": "Холодильник Samsung",
    "Samsung home appliance": "Бытовая техника Samsung",
    "Samsung monitor": "Монитор Samsung",
    "Tracker": "Трекер",
    "Tracker on Amazon's network": "Трекер в сети Amazon",
    "Tracker on Apple's network": "Трекер в сети Apple",
    "Tracker on Google's network": "Трекер в сети Google",
    "Tracker on Samsung's network": "Трекер в сети Samsung",
    "Windows IoT device": "Устройство Windows IoT",
    "Windows desktop": "Компьютер с Windows",
    "Windows laptop": "Ноутбук с Windows",
    "Windows phone": "Телефон с Windows",
    "Windows tablet": "Планшет с Windows",
    "Battery": "Батарея",
    "Full": "Полная",
    "Medium": "Средняя",
    "Low": "Низкая",
    "Very low": "Очень низкая",
    "Beacon ID": "Идентификатор маячка",
    "Major number": "Старший номер",
    "Minor number": "Младший номер",
    "Signal at 1 meter": "Сигнал на расстоянии 1 м",
    "Signal at 0 meters": "Сигнал на расстоянии 0 м",
    "Namespace": "Пространство имён",
    "Instance": "Экземпляр",
    "Temperature": "Температура",
    "Packets sent": "Отправлено пакетов",
    "Running for": "Время работы",
    "Packet number": "Номер пакета",
    "Humidity": "Влажность",
    "Pressure": "Давление",
    "Light": "Освещённость",
    "Weight": "Вес",
    "Dew point": "Точка росы",
    "Count": "Количество",
    "Energy": "Энергия",
    "Power": "Мощность",
    "Voltage": "Напряжение",
    "State": "Состояние",
    "Power supply": "Питание",
    "Opening": "Проём",
    "Air pollutants (VOC)": "Загрязнители воздуха (ЛОС)",
    "Moisture": "Влага",
    "Battery state": "Состояние батареи",
    "Battery charging": "Зарядка батареи",
    "Carbon monoxide": "Угарный газ",
    "Cold": "Холод",
    "Connectivity": "Подключение",
    "Door": "Дверь",
    "Garage door": "Гаражные ворота",
    "Gas detector": "Датчик газа",
    "Heat": "Нагрев",
    "Light detected": "Обнаружен свет",
    "Lock": "Замок",
    "Moisture detector": "Датчик влаги",
    "Motion": "Движение",
    "Moving": "Перемещение",
    "Occupancy": "Занятость",
    "Plug": "Вилка",
    "Presence": "Присутствие",
    "Problem": "Проблема",
    "Running": "Работает",
    "Safety": "Безопасность",
    "Smoke": "Дым",
    "Sound": "Звук",
    "Tamper": "Вскрытие",
    "Vibration": "Вибрация",
    "Window": "Окно",
    "Button": "Кнопка",
    "Command": "Команда",
    "Dimmer": "Диммер",
    "Rotation": "Поворот",
    "Distance": "Расстояние",
    "Duration": "Длительность",
    "Current": "Ток",
    "Speed": "Скорость",
    "UV index": "УФ-индекс",
    "Volume": "Объём",
    "Water flow": "Расход воды",
    "Gas": "Газ",
    "Water": "Вода",
    "Time": "Время",
    "Acceleration": "Ускорение",
    "Gyroscope": "Гироскоп",
    "Text": "Текст",
    "Raw": "Исходные данные",
    "Volume storage": "Объём в хранилище",
    "Conductivity": "Проводимость",
    "Direction": "Направление",
    "Precipitation": "Осадки",
    "Channel": "Канал",
    "Rotational speed": "Частота вращения",
    "Light level": "Уровень освещённости",
    "Settings revision": "Версия настроек",
    "Frequency": "Частота",
    "Progress": "Прогресс",
    "Device type": "Тип устройства",
    "Firmware": "Прошивка",
    "Closed": "Закрыто",
    "Open": "Открыто",
    "Normal": "Нормально",
    "Not charging": "Не заряжается",
    "Charging": "Заряжается",
    "Clear": "Не обнаружено",
    "Detected": "Обнаружено",
    "Disconnected": "Отключено",
    "Connected": "Подключено",
    "Hot": "Горячо",
    "No": "Нет",
    "Yes": "Да",
    "Locked": "Заперто",
    "Unlocked": "Не заперто",
    "Dry": "Сухо",
    "Wet": "Влажно",
    "Not moving": "Не движется",
    "Unplugged": "Отключено от сети",
    "Plugged in": "Подключено к сети",
    "Away": "Не дома",
    "Home": "Дома",
    "OK": "Всё в порядке",
    "Not running": "Не работает",
    "Unsafe": "Небезопасно",
    "Safe": "Безопасно",
    "Press": "Нажатие",
    "Double press": "Двойное нажатие",
    "Triple press": "Тройное нажатие",
    "Long press": "Долгое нажатие",
    "Long double press": "Долгое двойное нажатие",
    "Long triple press": "Долгое тройное нажатие",
    "Held": "Удерживается",
    "Released": "Отпущено",
    "Turned left": "Поворот влево",
    "Turned right": "Поворот вправо",
    "Toggle": "Переключить",
    "Step up": "Шаг вверх",
    "Step down": "Шаг вниз"
  },
  "de": {
    "Owner nearby": "Besitzer in der Nähe",
    "Away from its owner": "Vom Besitzer entfernt",
    "Just left its owner": "Gerade vom Besitzer getrennt",
    "On": "Ein",
    "On standby": "Im Standby",
    "Off": "Aus",
    "Encrypted": "Verschlüsselt",
    "Looking for a hotspot": "Sucht einen Hotspot",
    "Offers a hotspot": "Bietet einen Hotspot an",
    "Ready to be set up": "Bereit zur Einrichtung",
    "Battery and temperature": "Batterie und Temperatur",
    "Changing ID": "Wechselnde ID",
    "Unwanted tracking detection": "Erkennung unerwünschter Ortung",
    "AirPods or Beats": "AirPods oder Beats",
    "Android device": "Android-Gerät",
    "Apple device": "Apple-Gerät",
    "BTHome device": "BTHome-Gerät",
    "Eddystone beacon": "Eddystone-Beacon",
    "Find Hub device": "Find-Hub-Gerät",
    "Find My accessory": "„Wo ist?“-Zubehör",
    "Linux device": "Linux-Gerät",
    "Matter device": "Matter-Gerät",
    "Fitness machine": "Fitnessgerät",
    "Treadmill": "Laufband",
    "Cross trainer": "Crosstrainer",
    "Exercise bike": "Heimtrainer",
    "Rowing machine": "Rudergerät",
    "Stair climber": "Treppensteiger",
    "Step climber": "Stepper",
    "HomeKit accessory": "HomeKit-Zubehör",
    "HomeKit air conditioner": "HomeKit-Klimaanlage",
    "HomeKit air purifier": "HomeKit-Luftreiniger",
    "HomeKit bridge": "HomeKit-Bridge",
    "HomeKit button": "HomeKit-Taster",
    "HomeKit camera": "HomeKit-Kamera",
    "HomeKit dehumidifier": "HomeKit-Luftentfeuchter",
    "HomeKit door": "HomeKit-Tür",
    "HomeKit fan": "HomeKit-Ventilator",
    "HomeKit faucet": "HomeKit-Wasserhahn",
    "HomeKit garage door opener": "HomeKit-Garagentoröffner",
    "HomeKit heater": "HomeKit-Heizgerät",
    "HomeKit humidifier": "HomeKit-Luftbefeuchter",
    "HomeKit light": "HomeKit-Leuchte",
    "HomeKit lock": "HomeKit-Schloss",
    "HomeKit outlet": "HomeKit-Steckdose",
    "HomeKit range extender": "HomeKit-Repeater",
    "HomeKit security system": "HomeKit-Alarmanlage",
    "HomeKit sensor": "HomeKit-Sensor",
    "HomeKit shower": "HomeKit-Dusche",
    "HomeKit sprinkler": "HomeKit-Bewässerung",
    "HomeKit switch": "HomeKit-Schalter",
    "HomeKit thermostat": "HomeKit-Thermostat",
    "HomeKit window": "HomeKit-Fenster",
    "HomeKit window covering": "HomeKit-Beschattung",
    "Samsung TV": "Samsung-Fernseher",
    "Samsung audio device": "Samsung-Audiogerät",
    "Samsung device": "Samsung-Gerät",
    "Samsung fridge": "Samsung-Kühlschrank",
    "Samsung home appliance": "Samsung-Haushaltsgerät",
    "Samsung monitor": "Samsung-Monitor",
    "Tracker on Amazon's network": "Tracker im Amazon-Netzwerk",
    "Tracker on Apple's network": "Tracker im Apple-Netzwerk",
    "Tracker on Google's network": "Tracker im Google-Netzwerk",
    "Tracker on Samsung's network": "Tracker im Samsung-Netzwerk",
    "Windows IoT device": "Windows-IoT-Gerät",
    "Windows desktop": "Windows-PC",
    "Windows laptop": "Windows-Laptop",
    "Windows phone": "Windows-Handy",
    "Windows tablet": "Windows-Tablet",
    "Battery": "Batterie",
    "Full": "Voll",
    "Medium": "Mittel",
    "Low": "Niedrig",
    "Very low": "Sehr niedrig",
    "Beacon ID": "Beacon-ID",
    "Major number": "Major-Nummer",
    "Minor number": "Minor-Nummer",
    "Signal at 1 meter": "Signal in 1 m",
    "Signal at 0 meters": "Signal in 0 m",
    "Namespace": "Namensraum",
    "Instance": "Instanz",
    "Temperature": "Temperatur",
    "Packets sent": "Gesendete Pakete",
    "Running for": "Läuft seit",
    "Packet number": "Paketnummer",
    "Humidity": "Luftfeuchtigkeit",
    "Pressure": "Druck",
    "Light": "Licht",
    "Weight": "Gewicht",
    "Dew point": "Taupunkt",
    "Count": "Anzahl",
    "Energy": "Energie",
    "Power": "Leistung",
    "Voltage": "Spannung",
    "State": "Zustand",
    "Power supply": "Stromversorgung",
    "Opening": "Öffnung",
    "Air pollutants (VOC)": "Luftschadstoffe (VOC)",
    "Moisture": "Feuchtigkeit",
    "Battery state": "Batteriestand",
    "Battery charging": "Akku wird geladen",
    "Carbon monoxide": "Kohlenmonoxid",
    "Cold": "Kälte",
    "Connectivity": "Verbindung",
    "Door": "Tür",
    "Garage door": "Garagentor",
    "Gas detector": "Gasmelder",
    "Heat": "Hitze",
    "Light detected": "Licht erkannt",
    "Lock": "Schloss",
    "Moisture detector": "Feuchtigkeitsmelder",
    "Motion": "Bewegung",
    "Moving": "In Bewegung",
    "Occupancy": "Belegung",
    "Plug": "Stecker",
    "Presence": "Anwesenheit",
    "Running": "In Betrieb",
    "Safety": "Sicherheit",
    "Smoke": "Rauch",
    "Sound": "Geräusch",
    "Tamper": "Manipulation",
    "Window": "Fenster",
    "Button": "Taster",
    "Command": "Befehl",
    "Rotation": "Drehung",
    "Distance": "Entfernung",
    "Duration": "Dauer",
    "Current": "Strom",
    "Speed": "Geschwindigkeit",
    "UV index": "UV-Index",
    "Volume": "Volumen",
    "Water flow": "Wasserdurchfluss",
    "Water": "Wasser",
    "Time": "Zeit",
    "Acceleration": "Beschleunigung",
    "Gyroscope": "Gyroskop",
    "Raw": "Rohdaten",
    "Volume storage": "Gespeichertes Volumen",
    "Conductivity": "Leitfähigkeit",
    "Direction": "Richtung",
    "Precipitation": "Niederschlag",
    "Channel": "Kanal",
    "Rotational speed": "Drehzahl",
    "Light level": "Helligkeitsstufe",
    "Settings revision": "Einstellungsversion",
    "Frequency": "Frequenz",
    "Progress": "Fortschritt",
    "Device type": "Gerätetyp",
    "Closed": "Geschlossen",
    "Open": "Offen",
    "Not charging": "Lädt nicht",
    "Charging": "Lädt",
    "Clear": "Nichts erkannt",
    "Detected": "Erkannt",
    "Disconnected": "Getrennt",
    "Connected": "Verbunden",
    "Hot": "Heiß",
    "No": "Nein",
    "Yes": "Ja",
    "Locked": "Verriegelt",
    "Unlocked": "Entriegelt",
    "Dry": "Trocken",
    "Wet": "Nass",
    "Not moving": "Nicht in Bewegung",
    "Unplugged": "Ausgesteckt",
    "Plugged in": "Eingesteckt",
    "Away": "Abwesend",
    "Home": "Zuhause",
    "Not running": "Nicht in Betrieb",
    "Unsafe": "Unsicher",
    "Safe": "Sicher",
    "Press": "Gedrückt",
    "Double press": "Doppelt gedrückt",
    "Triple press": "Dreimal gedrückt",
    "Long press": "Lang gedrückt",
    "Long double press": "Lang doppelt gedrückt",
    "Long triple press": "Lang dreimal gedrückt",
    "Held": "Gehalten",
    "Released": "Losgelassen",
    "Turned left": "Nach links gedreht",
    "Turned right": "Nach rechts gedreht",
    "Toggle": "Umschalten",
    "Step up": "Stufe hoch",
    "Step down": "Stufe runter"
  }
};

let language = "en";

/** Use the language in the user's profile, or English if it isn't translated. */
function useLanguage(hass) {
  // Before a card has its own hass, and in the card picker, ask the page's.
  const from = hass || document.querySelector("home-assistant")?.hass;
  const wanted = from?.locale?.language || from?.language || "en";
  language = [wanted, wanted.split("-")[0]].find((name) => Object.hasOwn(TEXTS, name)) || "en";
  return language;
}

/** A text in the user's language, with its {placeholders} filled in. */
function t(key, values = {}) {
  const own = TEXTS[language][key];
  let text = own ?? TEXTS.en[key];
  if (typeof text === "object") {
    const rules = new Intl.PluralRules(own === undefined ? "en" : language);
    text = text[rules.select(values.count)] ?? text.other;
  }
  return text.replace(/\{(\w+)\}/g, (match, name) => values[name] ?? match);
}

const serviceLabel = (service) => SERVICE_NAMES[language]?.[service.type] || service.label;

// Values that say little by themselves, so they are only in the details.
const QUIET_VALUES = new Set(["Packet number", "Device type", "Firmware", "Major number", "Minor number", "Signal at 0 meters", "Signal at 1 meter", "Packets sent"]);
const macwhoText = (text) => MACWHO_TEXTS[language]?.[text] || text;

/* ---------- Data ---------- */

const KINDS = ["devices", "inactive_devices", "last_scan", "last_activity", "scan_now", "bluetooth_devices", "bluetooth_activity", "bluetooth_kind"];

/** Find Network Scanner's entities, whatever they were renamed to. */
function findEntities(hass, network) {
  const found = Object.fromEntries(KINDS.map((kind) => [kind, []]));
  for (const entity of Object.values(hass.entities || {})) {
    if (
      entity.platform === "network_scanner" &&
      found[entity.translation_key] &&
      (!network || entity.device_id === network)
    ) {
      found[entity.translation_key].push(entity.entity_id);
    }
  }
  return found;
}

const isDown = (state) => !state || state.state === "unavailable" || state.state === "unknown";

/** Devices from both lists of every network; active wins if two networks overlap. */
function readDevices(hass, entities) {
  const devices = new Map();
  for (const kind of ["devices", "inactive_devices"]) {
    for (const id of entities[kind]) {
      for (const device of hass.states[id]?.attributes.devices || []) {
        if (!devices.has(device.mac)) devices.set(device.mac, device);
      }
    }
  }
  return [...devices.values()];
}

const ipKey = (ip) =>
  ip ? ip.split(".").map((part) => part.padStart(3, "0")).join(".") : "999";

/* ---------- Words and icons ---------- */

const WORD_ICONS = [
  [/iphone|phone|pixel|galaxy/i, "cellphone"],
  [/ipad|tablet/i, "tablet"],
  [/macbook|laptop|notebook/i, "laptop"],
  [/watch/i, "watch"],
  [/\btv\b|television|roku/i, "television"],
  [/camera|doorbell/i, "cctv"],
  [/printer/i, "printer"],
  [/thermostat/i, "thermostat"],
  [/vacuum/i, "robot-vacuum"],
  [/speaker|homepod|echo|media player/i, "speaker"],
  [/plug|outlet/i, "power-socket-us"],
  [/light|bulb|lamp/i, "lightbulb"],
  [/switch/i, "toggle-switch"],
  [/router|gateway|access point/i, "router-wireless"],
  [/\bnas\b/i, "nas"],
  [/server/i, "server"],
  [/\block\b/i, "lock"],
  [/sensor/i, "gauge"],
  [/desktop|computer|\bpc\b/i, "desktop-classic"],
];
const VENDOR_ICONS = [
  [/espressif|tuya|shelly/i, "chip"],
  [/raspberry/i, "developer-board"],
  [/synology|qnap/i, "nas"],
  [/ubiquiti|tp-link|netgear|cisco|eero|aruba/i, "router-wireless"],
  [/brother|epson|canon/i, "printer"],
  [/sonos|bose/i, "speaker"],
  [/apple/i, "devices"],
  [/nintendo/i, "controller"],
];
// Most telling first: a device's icon comes from its first match.
const SERVICE_ICONS = [
  [/zwave/, "signal-variant"],
  [/home-assistant/, "home-automation"],
  [/ipp|printer|pdl-/, "printer"],
  [/scan/, "scanner"],
  [/androidtv|amzn|googlecast|airplay/, "television"],
  [/sonos|raop|spotify/, "speaker"],
  [/_nut/, "power-plug-battery"],
  [/hue/, "lightbulb"],
  [/matter|meshcop/, "hub"],
  [/esphome|shelly/, "chip"],
  [/smb|afp|adisk|sftp/, "folder-network"],
  [/plex/, "play-network"],
  [/ssh/, "console"],
  [/rfb/, "monitor-share"],
  [/sleep-proxy/, "sleep"],
  [/companion|apple|workstation/, "devices"],
  [/hap/, "home"],
  [/http/, "web"],
];
const COLORS = [BLUE, "#ff9800", "#66bb6a", "#ab47bc", "#ec407a", "#26a69a", "#f9a825", "#5c6bc0"];

const pick = (list, text) => list.find(([pattern]) => pattern.test(text || ""))?.[1];

const isUnknown = (device) => device.name === "Unknown Device";

function deviceName(device) {
  if (!isUnknown(device)) return device.name;
  // Some services are named after an ID; use the first that reads like a name.
  const announced = (device.services || [])
    .map((service) => service.name)
    .find((name) => !name.includes("@") && /[a-z]{3}/i.test(name));
  return device.ha_name || announced || device.hostname || device.name;
}

/** The name to show: "Unknown Device" is translated, real names never are. */
function shownName(device) {
  const name = deviceName(device);
  return name === "Unknown Device" ? t("unknown_device") : name;
}

const shownVendor = (vendor) => (vendor === "Unknown" ? t("unknown_vendor") : vendor);

const deviceType = (device) =>
  device.type && device.type !== "Unknown Device" ? device.type : "";

const deviceBrand = (device) =>
  device.manufacturer
    ? [device.manufacturer, device.model].filter(Boolean).join(" ")
    : device.vendor || "Unknown";

function deviceIcon(device) {
  const types = (device.services || []).map((service) => service.type);
  const main = SERVICE_ICONS.find(([pattern]) => types.some((type) => pattern.test(type)));
  return (
    pick(WORD_ICONS, deviceType(device)) ||
    pick(WORD_ICONS, deviceName(device)) ||
    pick(WORD_ICONS, device.kind) ||
    main?.[1] ||
    pick(VENDOR_ICONS, `${deviceBrand(device)} ${device.vendor}`)
  );
}

function deviceColor(device) {
  let hash = 7;
  for (const char of device.vendor || device.name) {
    hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  }
  return COLORS[hash % COLORS.length];
}

/** Escape text for HTML. Everything a device reports goes through this. */
const esc = (text) =>
  String(text ?? "").replace(
    /[&<>"']/g,
    (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]
  );

const icon = (name) => `<ha-icon icon="mdi:${name}"></ha-icon>`;

function duration(seconds) {
  if (seconds < 3600) return t("minutes", { count: Math.floor(seconds / 60) });
  if (seconds < DAY / 1000) return t("hours", { count: Math.floor(seconds / 3600) });
  return t("days", { count: Math.floor(seconds / 86400) });
}

const secondsSince = (time) => Math.max(0, (Date.now() - new Date(time)) / 1000);
const ago = (time) => {
  const seconds = secondsSince(time);
  return seconds < 60 ? t("just_now") : t("ago", { duration: duration(seconds) });
};

/** The language and 12/24-hour clock chosen in the user's profile. */
function timeFormat(hass) {
  const { language, time_format: format } = hass.locale || {};
  const options = { hour: "numeric", minute: "2-digit" };
  if (format === "12") options.hour12 = true;
  if (format === "24") options.hourCycle = "h23";
  return [format === "system" ? undefined : language, options];
}

/** The clock part of those options, for formats that can't have the others. */
const hours = ({ hour12, hourCycle }) => ({ ...(hour12 && { hour12 }), ...(hourCycle && { hourCycle }) });

/* ---------- The tab the cards on a page share ---------- */

const tab = {
  current: undefined,
  cards: new Set(),
  show(name) {
    this.current = name;
    this.cards.forEach((card) => card.render());
  },
};

/* ---------- Cards ---------- */

const BASE_CSS = `
  :host { display: block; height: 100%; }
  ha-card { height: 100%; box-sizing: border-box; display: flex; flex-direction: column; overflow: hidden; }
  .title { font-size: var(--ha-card-header-font-size, 24px); line-height: 1.3; padding: 14px 16px 6px;
    color: var(--ha-card-header-color, var(--primary-text-color)); }
  .list { flex: 1 1 auto; min-height: 0; overflow-y: auto; overscroll-behavior: contain; container-type: inline-size; }
  .sub { font-size: 12px; color: var(--secondary-text-color); overflow-wrap: anywhere; }
  .mono { font-family: var(--ha-font-family-code, monospace); font-size: 11px; }
  .empty { padding: 20px 16px; color: var(--secondary-text-color); }
  button { font: inherit; color: inherit; background: none; border: none; padding: 0; cursor: pointer; }
  button:focus-visible, summary:focus-visible, a:focus-visible, input:focus-visible {
    outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

class NetworkScannerCard extends HTMLElement {
  static css = "";
  static usesTab = false;

  setConfig(config) {
    this._language = useLanguage(this._hass);
    if (!config) throw new Error(t("invalid_config"));
    for (const key of ["max_height", "max_events"]) {
      if (config[key] !== undefined && !(Number(config[key]) >= 0)) {
        throw new Error(t("not_a_number", { option: key }));
      }
    }
    this._config = config;
    this._entities = undefined;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML =
      `<style>${BASE_CSS}${this.constructor.css}</style><ha-card>${this.layout()}</ha-card>`;
    this.connectEvents(this.shadowRoot);
    if (this._hass) this.render();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    if (!this._config) return;
    // The fixed texts are only written once, so start over in a new language.
    if (useLanguage(hass) !== this._language) this.setConfig(this._config);
    // hass changes with every state in Home Assistant; only a few matter here.
    if (!this._entities || old?.entities !== hass.entities) {
      this._entities = findEntities(hass, this._config.network);
    } else if (
      old.locale === hass.locale &&
      Object.values(this._entities).flat().every((id) => old.states[id] === hass.states[id])
    ) {
      return;
    }
    this.render();
  }

  connectedCallback() {
    if (this.constructor.usesTab) tab.cards.add(this);
    // Keep "3 min ago" right between scans.
    this._timer = setInterval(() => this.render(), 60000);
    this.render();
  }

  disconnectedCallback() {
    tab.cards.delete(this);
    clearInterval(this._timer);
  }

  render() {
    if (this._hass && this._entities && this._config) this.update(this._hass, this._entities);
  }

  $(selector) {
    return this.shadowRoot.querySelector(selector);
  }

  title() {
    return this._config.title ? `<div class="title">${esc(this._config.title)}</div>` : "";
  }

  listStyle(fallback) {
    const height = Number(this._config.max_height ?? fallback);
    return height ? `style="max-height:${height}px"` : "";
  }

  /** Why there's nothing to show, or undefined. */
  problem(hass, ids) {
    if (!ids.length) return t("not_set_up");
    if (ids.every((id) => isDown(hass.states[id]))) {
      return t("waiting");
    }
    return undefined;
  }

  connectEvents() {}
  getCardSize() { return 6; }
  getGridOptions() { return { columns: 12, min_columns: 6 }; }
}

/* ---------- Tiles: Active, Inactive, Scan ---------- */

class SummaryCard extends NetworkScannerCard {
  static usesTab = true;
  static css = `
    ha-card { background: none; border: none; box-shadow: none; overflow: visible; container-type: inline-size; height: auto; }
    .tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    .tile { display: flex; align-items: center; gap: 10px; padding: 10px; text-align: left; min-width: 0;
      background: var(--ha-card-background, var(--card-background-color));
      border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color));
      border-radius: var(--ha-card-border-radius, 12px); color: var(--primary-text-color); }
    .tile:hover { background: color-mix(in srgb, var(--c) 7%, var(--ha-card-background, var(--card-background-color))); }
    .tile[aria-pressed="true"] { border-color: var(--c); }
    .pic { flex: none; width: 36px; height: 36px; border-radius: 50%; display: grid; place-items: center;
      color: var(--c); background: color-mix(in srgb, var(--c) 20%, transparent); --mdc-icon-size: 22px; }
    .text { min-width: 0; }
    .name { font-size: 14px; font-weight: 500; }
    .name, .state { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .state { font-size: 12px; color: var(--secondary-text-color); }
    .busy ha-icon { animation: spin 1.6s linear infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) { .busy ha-icon { animation: none; } }
    @container (max-width: 380px) { .tile { flex-direction: column; text-align: center; gap: 5px; } .text { max-width: 100%; } }
  `;

  layout() {
    const tile = (id, name, symbol, color) =>
      `<button class="tile" data-id="${id}" style="--c:${color}"><span class="pic">${icon(symbol)}</span>` +
      `<span class="text"><div class="name">${esc(name)}</div><div class="state">–</div></span></button>`;
    return (
      '<div class="tiles">' +
      tile("active", t("active"), "lan-connect", GREEN) +
      tile("inactive", t("inactive"), "lan-disconnect", RED) +
      tile("scan", t("scan"), "radar", BLUE) +
      "</div>"
    );
  }

  connectEvents(root) {
    root.addEventListener("click", (event) => {
      const id = event.target.closest(".tile")?.dataset.id;
      if (id === "scan") this.scan();
      else if (id) tab.show(id);
    });
  }

  async scan() {
    const buttons = this._entities?.scan_now;
    if (this._scanning || !buttons?.length) return;
    this._scanning = this.lastScan();
    this.render();
    try {
      await this._hass.callService("button", "press", { entity_id: buttons });
      // The press can return before a queued scan runs, so wait for its result.
      await new Promise((resolve) => {
        this._scanDone = resolve;
        setTimeout(resolve, 30000);
        this.render();
      });
    } catch (err) {
      // Home Assistant has already shown the error.
    }
    this._scanning = this._scanDone = undefined;
    this.render();
  }

  lastScan() {
    const times = this._entities.last_scan
      .map((id) => this._hass.states[id])
      .filter((state) => !isDown(state))
      .map((state) => state.state)
      .sort();
    return times.at(-1) || "none";
  }

  update(hass, entities) {
    const count = (kind) => {
      const states = entities[kind].map((id) => hass.states[id]).filter((state) => !isDown(state));
      return states.length ? states.reduce((sum, state) => sum + Number(state.state), 0) : undefined;
    };
    const last = this.lastScan();
    if (this._scanDone && last !== this._scanning) this._scanDone();
    const devices = (total) =>
      total === undefined ? t("unavailable") : t("devices", { count: total });
    const text = {
      active: devices(count("devices")),
      inactive: devices(count("inactive_devices")),
      scan: this._scanning ? t("scanning") : last === "none" ? t("no_scan") : ago(last),
    };
    for (const tile of this.shadowRoot.querySelectorAll(".tile")) {
      const id = tile.dataset.id;
      tile.querySelector(".state").textContent = text[id];
      if (id !== "scan") tile.setAttribute("aria-pressed", String(tab.current === id));
      else tile.classList.toggle("busy", Boolean(this._scanning));
    }
  }

  getCardSize() { return 1; }
  static getStubConfig() { return {}; }
  static getConfigForm() { useLanguage(); return form([NETWORK]); }
}

/* ---------- Devices ---------- */

class DevicesCard extends NetworkScannerCard {
  static usesTab = true;
  static ignoreQuestion = "ignore_question";
  static css = `
    .bar { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; padding: 10px 16px;
      border-bottom: 1px solid var(--divider-color); }
    .tabs { display: flex; gap: 4px; }
    .tab { border-radius: 16px; padding: 6px 14px; font-size: 13px; font-weight: 500; color: var(--secondary-text-color); white-space: nowrap; }
    .tab:hover { background: color-mix(in srgb, var(--primary-color) 10%, transparent); }
    .tab[aria-selected="true"] { color: var(--primary-color); background: color-mix(in srgb, var(--primary-color) 18%, transparent); }
    input { flex: 1 1 130px; min-width: 0; box-sizing: border-box; font: inherit; font-size: 14px; padding: 7px 12px;
      color: var(--primary-text-color); background: color-mix(in srgb, var(--primary-text-color) 6%, transparent);
      border: 1px solid transparent; border-radius: 10px; }
    input::placeholder { color: var(--secondary-text-color); }
    .device { padding: 11px 16px; border-bottom: 1px solid var(--divider-color); }
    .device:last-child { border-bottom: none; }
    .top { display: grid; grid-template-columns: 38px minmax(0, 1fr) auto; gap: 12px; }
    .pic { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; font-weight: 600;
      color: var(--c); background: color-mix(in srgb, var(--c) 20%, transparent); --mdc-icon-size: 21px; }
    .info { line-height: 1.45; }
    .name { font-weight: 600; font-size: 15px; overflow-wrap: anywhere; }
    .pill { display: inline-block; border: 1px solid var(--c); color: var(--c); border-radius: 9px; padding: 0 7px;
      font-size: 10px; font-weight: 500; line-height: 15px; vertical-align: 2px; margin-left: 6px; }
    .new { background: ${BLUE}; border-color: ${BLUE}; color: #fff; }
    .status { font-size: 13px; min-width: 92px; white-space: nowrap; }
    .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; }
    .uptime { position: relative; height: 4px; margin-top: 6px; border-radius: 2px; overflow: hidden;
      background: var(--divider-color); }
    .uptime b, .uptime i { position: absolute; top: 0; bottom: 0; }
    .uptime b { right: 0; background: color-mix(in srgb, ${RED} 45%, var(--card-background-color)); }
    .uptime i { background: ${GREEN}; }
    .actions { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; margin: 5px 0 0 50px; font-size: 12px; }
    .actions button { color: var(--primary-color); font-weight: 500; padding: 3px 0; }
    .actions button[data-do="ignore"], .actions button[data-do="cancel"] { color: var(--secondary-text-color); }
    .actions button:disabled { opacity: .5; cursor: default; }
    .actions input { flex: 1 1 150px; max-width: 280px; }
    .actions .note { flex: 1 1 100%; color: var(--secondary-text-color); }
    .actions .error { flex: 1 1 100%; color: var(--error-color, ${RED}); }
    details { margin-left: 50px; }
    summary { cursor: pointer; list-style: none; border-radius: 6px; }
    summary::-webkit-details-marker { display: none; }
    .chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px; }
    .chip { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; padding: 2px 9px; border-radius: 11px;
      background: color-mix(in srgb, var(--c) 16%, transparent); --mdc-icon-size: 14px; }
    .chip ha-icon, .service ha-icon { color: var(--c); flex: none; }
    .arrow { font-size: 11px; padding: 2px 4px; color: var(--secondary-text-color); }
    .arrow::before { content: attr(data-show) " ▾"; }
    details[open] > summary .arrow::before { content: attr(data-hide) " ▴"; }
    .services { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr)); gap: 8px;
      margin-top: 10px; align-items: start; }
    .service { border: 1px solid var(--divider-color); border-radius: 10px; padding: 9px 11px; min-width: 0; --mdc-icon-size: 18px; }
    .service:has(details[open]) { grid-column: 1 / -1; }
    .service details { margin: 5px 0 0; }
    .service summary { font-size: 11px; color: var(--secondary-text-color); }
    .head { display: flex; align-items: center; gap: 7px; font-weight: 600; font-size: 13px; }
    .head a { margin-left: auto; color: var(--primary-color); text-decoration: none; font-weight: 500; font-size: 12px; white-space: nowrap; }
    dl { display: grid; grid-template-columns: fit-content(40%) minmax(0, 1fr); gap: 3px 14px; margin: 7px 0 0;
      max-height: 260px; overflow: auto; }
    dt { color: var(--secondary-text-color); overflow-wrap: anywhere; }
    dd { margin: 0; overflow-wrap: anywhere; }
    .info .mono { white-space: nowrap; }
    @container (max-width: 480px) { .device > details { margin-left: 0; } dl { grid-template-columns: minmax(60px, 35%) minmax(0, 1fr); } }
    @container (max-width: 340px) {
      .top { grid-template-columns: 38px minmax(0, 1fr); gap: 4px 12px; }
      .status { grid-column: 2; display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 10px; }
      .uptime { flex: 1 1 100%; }
    }
  `;

  layout() {
    this._open = this._open || new Set();
    this._rows = new Map();
    // The device being named or ignored: {mac, mode, value, error, busy}.
    this._edit = undefined;
    const button = (id, name) =>
      `<button class="tab" role="tab" data-tab="${id}">${esc(name)} <span></span></button>`;
    const tabs = this._config.show_tabs !== false
      ? `<div class="tabs" role="tablist" aria-label="${esc(t("device_list"))}">${button("active", t("active"))}${button("inactive", t("inactive"))}</div>` : "";
    const search = this._config.show_search !== false
      ? `<input type="search" placeholder="${esc(t("search"))}" aria-label="${esc(t("search_devices"))}">` : "";
    return (
      this.title() +
      (tabs || search ? `<div class="bar">${tabs}${search}</div>` : "") +
      `<div class="list" ${this.listStyle(600)}><div class="devices"></div><div class="empty" hidden></div></div>`
    );
  }

  connectEvents(root) {
    root.querySelector(".tabs")?.addEventListener("click", (event) => {
      const button = event.target.closest(".tab");
      if (button) tab.show(button.dataset.tab);
    });
    root.querySelector(".bar input")?.addEventListener("input", () => this.render());
    const devices = root.querySelector(".devices");
    devices.addEventListener("click", (event) => {
      const button = event.target.closest("[data-do]");
      if (button) this.act(button.dataset.do, button.closest("[data-mac]").dataset.mac);
    });
    devices.addEventListener("input", (event) => {
      if (this._edit && event.target.matches(".actions input")) this._edit.value = event.target.value;
    });
    devices.addEventListener("keydown", (event) => {
      if (!event.target.matches(".actions input") || event.isComposing) return;
      // Without preventDefault the key would also press the button that gets the focus.
      if (event.key === "Enter") { event.preventDefault(); this.act("save", this._edit.mac); }
      if (event.key === "Escape") this.act("cancel", this._edit.mac);
    });
    // "toggle" doesn't bubble, so catch it on the way down.
    devices.addEventListener("toggle", (event) => {
      const { key } = event.target.dataset;
      if (event.target.open) this._open.add(key);
      else if (event.target.isConnected) this._open.delete(key);
    }, true);
  }

  update(hass, entities) {
    const shown = tab.current || (this._config.default_tab === "inactive" ? "inactive" : "active");
    const all = readDevices(hass, entities);
    const isActive = (device) => device.status === "active";
    for (const button of this.shadowRoot.querySelectorAll(".tab")) {
      const active = button.dataset.tab === "active";
      button.setAttribute("aria-selected", String(button.dataset.tab === shown));
      button.querySelector("span").textContent = all.filter((d) => isActive(d) === active).length;
    }

    const search = (this.$(".bar input")?.value || "").trim().toLowerCase();
    const devices = all
      .filter((device) => isActive(device) === (shown === "active"))
      .filter((device) => !search || this.searchText(device).includes(search));
    // The inactive list keeps the sensor's order: most recently seen first.
    if (shown === "active") devices.sort((a, b) => ipKey(a.ip).localeCompare(ipKey(b.ip)));

    this.showRows(devices);
    const empty = this.$(".empty");
    empty.hidden = devices.length > 0;
    empty.textContent =
      this.problem(hass, entities.devices) ||
      (shown === "active"
        ? t(search ? "no_active_match" : "no_active")
        : t(search ? "no_inactive_match" : "no_inactive"));
  }

  /** The devices that can be named or ignored here. */
  known() {
    return readDevices(this._hass, this._entities);
  }

  /** What a device goes by now, to start from when naming it. */
  nameNow(mac) {
    const device = this.known().find((d) => d.mac === mac);
    const name = device ? deviceName(device) : "";
    return name === "Unknown Device" ? "" : name;
  }

  /** Handle the buttons under a device. */
  async act(what, mac) {
    if (this._edit?.busy) return;
    if (what === "name" || what === "ignore") {
      this._edit = { mac, mode: what, value: this.nameNow(mac) };
      this.render();
      const field = this.$(".actions input") || this.$('.actions [data-do="confirm"]');
      field?.focus();
      field?.select?.();
      return;
    }
    if (what === "cancel") {
      this._edit = undefined;
      this.render();
      this.focusRow(mac);
      return;
    }
    const edit = this._edit;
    if (!edit) return;
    const name = edit.value.trim();
    if (edit.mode === "name" && (!name || name.includes(";"))) {
      edit.error = t("bad_name");
      this.render();
      return;
    }
    edit.busy = true;
    edit.error = undefined;
    this.render();
    try {
      if (edit.mode === "name") {
        await this._hass.callService("network_scanner", "name_device", { mac, name }, undefined, false);
      } else {
        await this._hass.callService("network_scanner", "ignore_device", { mac }, undefined, false);
      }
      this._edit = undefined;
    } catch (err) {
      edit.busy = false;
      edit.error = err?.message || t("failed");
    }
    this.render();
    this.focusRow(mac);
  }

  /** Keep the keyboard where it was after a device's buttons are redrawn. */
  focusRow(mac) {
    const row = [...this.shadowRoot.querySelectorAll("[data-mac]")].findLast((element) => element.dataset.mac === mac);
    row?.querySelector(".actions input, .actions button")?.focus();
  }

  /** The buttons under a device. ``note`` is shown while naming it. */
  actions(device, { ignore = true, note = "" } = {}) {
    // Names are saved in Network Scanner's settings, which only administrators can change.
    if (this._config.show_actions === false || !this._hass.user?.is_admin) return "";
    const unknown = isUnknown(device);
    const edit = this._edit?.mac === device.mac ? this._edit : undefined;
    const button = (what, text) =>
      `<button data-do="${what}"${edit?.busy ? " disabled" : ""}>${esc(text)}</button>`;
    const error = edit?.error ? `<span class="error" role="alert">${esc(edit.error)}</span>` : "";
    if (edit?.mode === "name") {
      // The typed text isn't part of the row, so typing doesn't redraw it.
      return `<div class="actions"><input aria-label="${esc(t("name"))}" placeholder="${esc(t("name"))}" maxlength="100"${edit.busy ? " disabled" : ""}>` +
        `${button("save", t(edit.busy ? "saving" : "save"))}${button("cancel", t("cancel"))}${note && `<span class="note">${esc(note)}</span>`}${error}</div>`;
    }
    if (edit?.mode === "ignore") {
      return `<div class="actions"><span class="note">${esc(t(this.constructor.ignoreQuestion))}</span>` +
        `${button("confirm", t(edit.busy ? "ignoring" : "ignore_it"))}${button("cancel", t("cancel"))}${error}</div>`;
    }
    return unknown
      ? `<div class="actions">${button("name", t("name_it"))}${ignore ? button("ignore", t("ignore")) : ""}</div>`
      : "";
  }

  /** Update only the rows that changed, so open details and focus survive a scan. */
  showRows(devices) {
    const list = this.$(".devices");
    const rows = new Map();
    let place = list.firstElementChild;
    for (const device of devices) {
      const html = this.device(device);
      let row = this._rows.get(device.mac);
      if (!row || row.html !== html) {
        const template = document.createElement("template");
        template.innerHTML = html;
        const element = template.content.firstElementChild;
        const field = element.querySelector(".actions input");
        if (field) field.value = this._edit.value;
        const before = field && row?.element.querySelector(".actions input");
        const typing = before && before === this.shadowRoot.activeElement;
        const caret = typing && [before.selectionStart, before.selectionEnd];
        if (row) {
          if (place === row.element) place = element;
          row.element.replaceWith(element);
        }
        if (typing) queueMicrotask(() => { field.focus(); field.setSelectionRange(...caret); });
        row = { html, element };
      }
      if (row.element === place) place = place.nextElementSibling;
      else list.insertBefore(row.element, place);
      rows.set(device.mac, row);
    }
    for (const [mac, row] of this._rows) if (!rows.has(mac)) row.element.remove();
    this._rows = rows;
  }

  searchText(device) {
    return [
      shownName(device), device.name, device.ha_name, deviceType(device), device.kind, device.ip, device.mac,
      device.vendor, shownVendor(device.vendor), deviceBrand(device), device.hostname,
      ...(device.services || []).flatMap((s) => [serviceLabel(s), s.label, s.type, s.name, s.host, ...Object.values(s.details)]),
    ].join(" ").toLowerCase();
  }

  details(key, summary, body) {
    return `<details data-key="${esc(key)}"${this._open.has(key) ? " open" : ""}><summary>${summary}</summary>${body}</details>`;
  }

  device(device) {
    const services = device.services || [];
    const brand = deviceBrand(device);
    const symbol = deviceIcon(device);
    const labels = [...new Map(services.map((service) => [service.label, service])).values()];
    const isNew = device.first_seen && Date.now() - new Date(device.first_seen) < DAY;
    return (
      `<div class="device" data-mac="${esc(device.mac)}" style="--c:${deviceColor(device)}"><div class="top">` +
      `<div class="pic">${symbol ? icon(symbol) : esc((brand !== "Unknown" ? brand : shownName(device))[0]?.toUpperCase())}</div>` +
      `<div class="info"><span class="name">${esc(shownName(device))}</span>` +
      (isNew ? `<span class="pill new">${esc(t("new_badge"))}</span>` : "") +
      (deviceType(device) ? `<span class="pill">${esc(deviceType(device))}</span>` : "") +
      `<div class="sub">${esc(device.ip || t("no_ip"))} · ${esc(shownVendor(brand))}</div>` +
      (device.vendor && device.vendor !== brand ? `<div class="sub">${esc(shownVendor(device.vendor))}</div>` : "") +
      `<div class="sub mono">${esc(device.mac)}</div></div>${this.status(device)}</div>` +
      this.actions(device) +
      (services.length
        ? this.details(
            device.mac,
            `<div class="chips">${labels
              .map((s) => `<span class="chip">${this.serviceIcon(s)}${esc(serviceLabel(s))}</span>`)
              .join("")}<span class="arrow" data-show="${esc(t("show"))}" data-hide="${esc(t("hide"))}"></span></div>`,
            `<div class="services">${services.map((s) => this.service(device, s)).join("")}</div>`
          )
        : "") +
      "</div>"
    );
  }

  status(device) {
    const [color, text] =
      device.status !== "active"
        ? [RED, device.last_seen ? t("seen", { ago: ago(device.last_seen) }) : t("never_seen")]
        : device.in_latest_scan === false
          ? [AMBER, t("seen", { ago: ago(device.last_seen) })]
          : [GREEN, device.online_since && secondsSince(device.online_since) >= 60
              ? t("online_for", { duration: duration(secondsSince(device.online_since)) }) : t("online")];
    const start = Date.now() - DAY;
    const at = (time) => Math.min(100, Math.max(0, ((new Date(time) - start) / DAY) * 100));
    const periods = device.online_periods || [];
    // Time before the device was first seen is neither online nor offline.
    const known = device.first_seen ? at(device.first_seen) : 100;
    const bar = [`<b style="left:${known.toFixed(1)}%"></b>`].concat(periods.map(([from, to], index) => {
      const end = index === periods.length - 1 && device.status === "active" ? 100 : at(to);
      return `<i style="left:${at(from).toFixed(1)}%;width:${Math.max(end - at(from), 0.5).toFixed(1)}%"></i>`;
    }));
    const uptime = device.uptime == null ? "" : ` title="${esc(t("uptime", { percent: Number(device.uptime) }))}"`;
    return (
      `<div class="status"><span><span class="dot" style="background:${color}"></span>${esc(text)}</span>` +
      (device.response_time != null ? `<div class="sub">${esc(t("milliseconds", { count: device.response_time }))}</div>` : "") +
      `<div class="uptime"${uptime}>${bar.join("")}</div></div>`
    );
  }

  serviceIcon(service) {
    return icon(pick(SERVICE_ICONS, service.type) || "lan-connect");
  }

  service(device, service) {
    const others = service.addresses.filter((address) => address !== device.ip);
    const facts = [[t("type"), service.type], ...(others.length ? [[t("other_addresses"), others.join(", ")]] : []),
      ...Object.entries(service.details)];
    const web = /^_(https?)\._tcp$/.exec(service.type);
    const port = Number(service.port);
    const link = web && device.ip && port
      ? `<a target="_blank" rel="noopener noreferrer" href="${web[1]}://${esc(device.ip)}:${port}">${esc(t("open"))} ↗</a>` : "";
    return (
      `<div class="service"><div class="head">${this.serviceIcon(service)}${esc(serviceLabel(service))}${link}</div>` +
      `<div class="sub">${esc(service.name)}</div>` +
      `<div class="sub mono">${esc(service.host)}${port ? `:${port}` : ""}</div>` +
      this.details(
        `${device.mac} ${service.type} ${service.name}`,
        esc(t("details", { count: facts.length })),
        `<dl class="mono">${facts
          .map(([name, value]) => `<dt>${esc(name)}</dt><dd>${value === null || value === "" ? "–" : esc(value)}</dd>`)
          .join("")}</dl>`
      ) +
      "</div>"
    );
  }

  static getStubConfig() { return {}; }
  static getConfigForm() {
    useLanguage();
    return form([
      TITLE,
      { name: "default_tab", selector: { select: { mode: "dropdown", options: [
        { value: "active", label: t("active") }, { value: "inactive", label: t("inactive") }] } } },
      MAX_HEIGHT,
      { name: "show_tabs", default: true, selector: { boolean: {} } },
      { name: "show_search", default: true, selector: { boolean: {} } },
      { name: "show_actions", default: true, selector: { boolean: {} } },
      NETWORK,
    ]);
  }
}

/* ---------- Activity ---------- */

const EVENTS = { new: [BLUE, "event_new"], back: [GREEN, "event_back"], left: [GRAY, "event_left"], here: [GRAY, "event_here"] };

class ActivityCard extends NetworkScannerCard {
  static source = "last_activity";
  static css = `
    .events { padding: 0 16px 10px; }
    .empty { padding: 10px 0; }
    .day { position: sticky; top: 0; z-index: 2; font-weight: 500; font-size: 14px; padding: 10px 0 6px;
      background: var(--ha-card-background, var(--card-background-color)); }
    .event { display: flex; gap: 14px; position: relative; }
    .event:not(.last)::before { content: ""; position: absolute; left: 4px; top: 24px; bottom: -12px; width: 2px; background: var(--divider-color); }
    .dot { flex: none; width: 10px; height: 10px; border-radius: 50%; margin-top: 14px; background: var(--c); z-index: 1; }
    .line { flex: 1; min-width: 0; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 2px 12px; padding: 9px 0;
      border-bottom: 1px solid var(--divider-color); }
    .last .line { border-bottom: none; }
    .who, .what { font-size: 14px; overflow-wrap: anywhere; }
    .who { font-weight: 500; }
    .what, .when { text-align: right; white-space: nowrap; }
  `;

  layout() {
    return `${this.title()}<div class="list" ${this.listStyle(400)}><div class="events"></div></div>`;
  }

  /** Who an event is about, more about it, and what happened with its color. */
  describe(event, byMac) {
    const vendor = event.vendor && event.vendor !== "Unknown" ? event.vendor : "";
    const known = deviceName({ hostname: event.hostname, ...byMac.get(event.mac), name: event.name });
    const who = known !== "Unknown Device" ? known : vendor || event.mac;
    const [color, what] = EVENTS[event.event] || [GRAY];
    return {
      who, color, what: what ? t(what) : event.event,
      facts: [event.away ? t("away", { duration: duration(event.away) }) : "", event.ip, vendor !== who ? vendor : ""],
    };
  }

  /** What happened, newest first. */
  events(hass, source) {
    return source
      .flatMap((id) => hass.states[id]?.attributes.entries || [])
      .map((entry) => ({ ...entry, at: new Date(entry.time) }))
      .sort((a, b) => b.at - a.at)
      .slice(0, Number(this._config.max_events ?? 30) || undefined);
  }

  /** What to show without any events. */
  nothing(hass, source) {
    return source.length ? t("nothing_yet") : this.problem(hass, []);
  }

  update(hass, entities) {
    const source = entities[this.constructor.source];
    const byMac = new Map(readDevices(hass, entities).map((device) => [device.mac, device]));
    const midnight = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
    const events = this.events(hass, source);
    const [language, clock] = timeFormat(hass);
    const today = midnight(new Date());
    const heading = (date) => {
      const days = Math.round((today - midnight(date)) / DAY);
      const text = date.toLocaleDateString(language, { year: "numeric", month: "long", day: "numeric" });
      return (days === 0 ? `${t("today")} · ` : days === 1 ? `${t("yesterday")} · ` : "") + text;
    };
    const html = events.map((event, index) => {
      const day = midnight(event.at);
      const before = events[index - 1];
      const after = events[index + 1];
      const { who, facts, color, what, more = "" } = this.describe(event, byMac);
      return (
        (!before || midnight(before.at) !== day ? `<div class="day">${esc(heading(event.at))}</div>` : "") +
        `<div class="event${!after || midnight(after.at) !== day ? " last" : ""}" style="--c:${color}"><span class="dot"></span>` +
        `<div class="line"><span class="who">${esc(who)}</span><span class="what">${esc(what)}</span>` +
        `<span class="sub">${esc(facts.filter(Boolean).join(" · "))}</span>` +
        `<span class="sub when">${esc(event.at.toLocaleTimeString(language, clock))}</span>${more}</div></div>`
      );
    }).join("");
    const next = html || `<div class="empty">${esc(this.nothing(hass, source))}</div>`;
    if (next !== this._html) this.$(".events").innerHTML = this._html = next;
  }

  setConfig(config) {
    this._html = undefined;
    super.setConfig(config);
  }

  static getStubConfig() { useLanguage(); return { title: t("activity") }; }
  static getConfigForm() {
    useLanguage();
    return form([
      TITLE,
      { name: "max_events", selector: { number: { min: 1, max: 50, mode: "box" } } },
      MAX_HEIGHT,
      NETWORK,
    ]);
  }
}

/* ---------- Bluetooth ---------- */

const MACWHO_DOCS = "https://github.com/parvez/network_scanner/blob/main/docs/configuration.md#vendor-names-from-macwho";
const ASK_EVERY = 5000; // how often to ask what is nearby
// A device whose address changes has a new one soon after its last message.
// The integration counts the same way: see COUNT_WINDOW in bluetooth_tracking.py.
const COUNTED = 180;

const BLUETOOTH_ICONS = [
  [/airtag|tile|smarttag|chipolo|pebblebee|find my|find hub|tracker/i, "map-marker"],
  [/airpods|beats|buds|audio/i, "headphones"],
  [/beacon/i, "access-point"],
  [/fitness|treadmill|trainer|climber|rowing|exercise/i, "dumbbell"],
  [/fridge|appliance/i, "fridge"],
  [/garage/i, "garage"],
  [/windows|surface|xbox/i, "microsoft-windows-classic"],
  [/homekit|matter/i, "home"],
  [/apple device/i, "devices"],
];

const unique = (list) => [...new Set(list.filter(Boolean))];

/** The types macwho gave, translated, and marked if only one source describes them. */
function typeText({ types = [], likely }) {
  const text = types.map(macwhoText).join(", ");
  return text && likely ? t("likely", { text }) : text;
}

/** What to call a Bluetooth device or a kind of them, without a name from Network Scanner. */
const kindTitle = (own, device, company) => own || typeText(device) || company || t("unknown_device");

/** Companies that macwho has no name for come as numbers. */
const companyText = (company) =>
  /^0x[0-9A-F]{4}(, 0x[0-9A-F]{4})*$/.test(company || "") ? t("company_number", { id: company }) : company;

/**
 * What kind of address it is. The first two bits of a random one say more, but
 * not for sure if both are 1: that means "stays the same", and AirTags use it
 * for addresses that change.
 */
function addressText({ address, address_type: type }) {
  if (type !== "random") return t(type === "public" ? "address_public" : "address_unknown");
  return t(["address_temporary", "address_changes"][parseInt(address.slice(0, 2), 16) >> 6] || "address_random");
}

/** What a device's messages measure or contain, as [name, value]. */
const valuesOf = (ad) =>
  [...new Map(ad.messages.flatMap((m) => m.values).map(({ name, value }) => [`${name} ${value}`, [name, value]])).values()];

/** The values to show in a row. IDs are too long for it. */
const shortValues = (ad) =>
  valuesOf(ad)
    .filter(([name, value]) => !QUIET_VALUES.has(name) && !/^[0-9A-F-]{12,}$/.test(value))
    .map(([name, value]) => `${macwhoText(name)}: ${macwhoText(value)}`)
    .join(", ");

/** Everything known about a device. ``more`` are rows to add, and ``end`` is HTML for the last ones. */
function bluetoothFacts(ad, more = [], end = "") {
  const { messages } = ad;
  const rows = [];
  for (const { id, name } of new Map(messages.map((m) => [m.id, m])).values()) {
    const said = unique(messages.filter((m) => m.id === id).map((m) => {
      const text = unique([m.type, m.message, m.status]).map(macwhoText).join(", ");
      return text && m.confidence === "reported" ? t("likely", { text }) : text;
    }));
    const service = id.startsWith("service:");
    rows.push([t(service ? "fact_service" : "fact_company", { id: id.replace("service:", "") }), [name, ...said].filter(Boolean).join(" · ")]);
  }
  rows.push(...valuesOf(ad).map(([name, value]) => [macwhoText(name), macwhoText(value)]));
  rows.push([t("fact_address"), ad.address], [t("fact_address_type"), addressText(ad)]);
  if (ad.vendor) rows.push([t("fact_from_address"), ad.vendor]);
  if (ad.private_services.length) rows.push([t("fact_services"), ad.private_services.join(", ")]);
  for (const [id, data] of Object.entries({ ...ad.manufacturer_data, ...ad.service_data })) rows.push([t("fact_data", { id }), data]);
  if (ad.raw) rows.push([t("fact_raw"), ad.raw]);
  if (ad.power !== null) rows.push([t("fact_power"), t("signal", { count: ad.power })]);
  rows.push([t("fact_adapter"), ad.source], ...more);
  const list = (items) => items.map(([name, value]) => `<dt>${esc(name)}</dt><dd>${esc(value || "–")}</dd>`).join("");
  return (
    `<dl class="mono">${list(rows)}${end}</dl>` +
    (ad.packet.length ? `<div class="part">${esc(t("fact_packet"))}</div><dl class="mono">${list(ad.packet.map(({ name, value }) => [name, value]))}</dl>` : "")
  );
}

const bluetoothIcon = (...texts) =>
  texts.map((text) => pick(BLUETOOTH_ICONS, text) || pick(WORD_ICONS, text)).find(Boolean) || "bluetooth";

/**
 * What is nearby now comes from Home Assistant's Bluetooth, every few seconds.
 * With tracking on, the sensor adds what was there before: devices that keep
 * their address or have a name, and how many there are of each other kind.
 */
class BluetoothCard extends DevicesCard {
  static usesTab = false;
  static ignoreQuestion = "bluetooth_ignore_question";
  static css = `${DevicesCard.css}
    .count { font-size: 13px; color: var(--secondary-text-color); white-space: nowrap; }
    .status { min-width: 0; text-align: right; }
    .status.followed { min-width: 92px; text-align: left; }
    .note-bar { padding: 8px 16px; font-size: 13px; color: var(--secondary-text-color); border-bottom: 1px solid var(--divider-color); }
    .note-bar a { color: var(--primary-color); }
    .member { border-top: 1px solid var(--divider-color); padding: 7px 0; }
    .member > .row { display: flex; justify-content: space-between; gap: 12px; font-size: 13px; }
    .member .row > :last-child { white-space: nowrap; }
    .member details { margin-left: 0; }
    details .actions { margin-left: 0; }
    .members { margin-top: 7px; }
    [hidden] { display: none !important; }
    dl { max-height: none; }
    .part { margin-top: 10px; font-size: 13px; }
  `;

  layout() {
    this._ads = this._ads || new Map();
    this._shown = this._config.default_tab === "inactive" ? "inactive" : "active";
    return super.layout()
      .replace('<div class="bar">', '<div class="bar"><span class="count"></span>')
      .replace('<div class="list"', '<div class="note-bar" hidden></div><div class="list"');
  }

  connectEvents(root) {
    super.connectEvents(root);
    // Its tabs are its own: the tiles only count devices on the network.
    root.querySelector(".tabs")?.addEventListener("click", (event) => {
      const button = event.target.closest(".tab");
      if (!button) return;
      event.stopImmediatePropagation();
      this._shown = button.dataset.tab;
      this.render();
    }, true);
  }

  setConfig(config) {
    super.setConfig(config);
    const { min_signal: weakest } = config;
    if (weakest !== undefined && weakest !== null && !Number.isFinite(Number(weakest))) {
      throw new Error(t("not_a_number", { option: "min_signal" }));
    }
  }

  connectedCallback() {
    super.connectedCallback();
    this._ask = setInterval(() => { if (!document.hidden) this.ask(); }, ASK_EVERY);
    this.ask();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._ask);
  }

  set hass(hass) {
    const first = !this._hass;
    super.hass = hass;
    if (first && this.isConnected) this.ask();
  }

  /** Why the card can't show what is nearby now, or undefined. */
  blocked(hass) {
    if (!hass.config?.components?.includes("bluetooth")) return t("bluetooth_missing");
    return hass.user?.is_admin ? undefined : t("bluetooth_admin");
  }

  /** Get what is nearby now. */
  async ask() {
    if (this._asking || !this._hass || !this._config || this.blocked(this._hass)) return;
    this._asking = true;
    try {
      const { macwho, now, devices } = await this._hass.callWS({ type: "network_scanner/bluetooth/nearby" });
      // The clocks of this device and Home Assistant can differ.
      const behind = Date.now() / 1000 - now;
      this._ads = new Map(devices.map((ad) => {
        const before = this._ads.get(ad.address);
        // The signal jumps around, so go by its average.
        return [ad.address, { ...ad, heard: ad.heard + behind, signal: before ? (before.signal + ad.signal) / 2 : ad.signal }];
      }));
      this._macwho = macwho;
      this._error = undefined;
      this._answered = true;
    } catch (err) {
      this._error = err?.message || t("failed");
      this._ads.clear();
    }
    this._asking = false;
    this.render();
  }

  known() {
    return this._entities.bluetooth_devices
      .flatMap((id) => this._hass.states[id]?.attributes.devices || [])
      .map((device) => ({ ...device, hostname: device.own_name }));
  }

  nameNow(mac) {
    return super.nameNow(mac) || this._ads.get(mac)?.name || "";
  }

  strongEnough(ad) {
    const { min_signal: weakest } = this._config;
    return weakest === undefined || weakest === null || ad.signal >= Number(weakest);
  }

  /** Rows for devices nearby: those of the same kind share one. */
  groups(ads, together) {
    const groups = new Map();
    for (const ad of ads) {
      const key = together(ad) ? ad.group : ad.address;
      groups.set(key, [...(groups.get(key) || []), ad]);
    }
    const strongest = (group) => Math.max(...group.map((ad) => ad.signal));
    return [...groups].map(([key, group]) => ({
      mac: key, count: group.length,
      group: group.sort((a, b) => a.address.localeCompare(b.address)),
      // In steps, so that rows don't keep changing places.
      order: Math.round(strongest(group) / 6),
    })).sort((a, b) => b.order - a.order || a.mac.localeCompare(b.mac));
  }

  /** Rows without tracking: everything nearby. */
  liveRows() {
    // Devices that nothing is known about aren't of the same kind.
    const together = (ad) => this._config.group !== false && !ad.name && /[^|]/.test(ad.group);
    return this.groups([...this._ads.values()].filter((ad) => this.strongEnough(ad)), together);
  }

  /** Rows with tracking: {active, inactive}. */
  trackedRows(live) {
    const rows = { active: [], inactive: [] };
    const name = (device) => (isUnknown(device) ? device.own_name || typeText(device) || device.vendor : device.name);
    const seen = new Set();
    for (const followed of this.known()) {
      if (seen.has(followed.mac)) continue;
      seen.add(followed.mac);
      const ad = this._ads.get(followed.mac);
      const active = followed.status === "active";
      if (active && ad && !this.strongEnough(ad)) continue;
      rows[followed.status].push({ mac: followed.mac, followed, group: active && ad ? [ad] : [], last: followed.last_seen, count: 1 });
    }
    rows.active.sort((a, b) => name(a.followed).localeCompare(name(b.followed)) || a.mac.localeCompare(b.mac));

    const kinds = new Map();
    for (const kind of this._entities.bluetooth_devices.flatMap((id) => this._hass.states[id]?.attributes.kinds || [])) {
      // Two networks can both follow Bluetooth, and then hear the same.
      if (!(kinds.get(kind.key)?.count >= kind.count)) kinds.set(kind.key, kind);
    }
    const counted = [...this._ads.values()].filter((ad) => !ad.public && !seen.has(ad.address) && Date.now() / 1000 - ad.heard < COUNTED);
    const nearby = live
      ? this.groups(counted.filter((ad) => this.strongEnough(ad)), () => this._config.group !== false)
      : [...kinds.values()].filter((kind) => kind.count).map((kind) => ({ mac: kind.key, kind, group: [], count: kind.count }));
    const here = new Set(live ? counted.map((ad) => ad.group) : []);
    rows.active.push(...nearby.map((row) => ({ ...row, counted: true })));
    for (const kind of kinds.values()) {
      if (!kind.count && !here.has(kind.key)) rows.inactive.push({ mac: kind.key, kind, group: [], count: 0, counted: true, last: kind.last_seen });
    }
    rows.inactive.sort((a, b) => String(b.last || "").localeCompare(String(a.last || "")));
    return rows;
  }

  update(hass) {
    const blocked = this.blocked(hass);
    const live = !blocked && this._answered && !this._error;
    const tracked = this._entities.bluetooth_devices.length > 0;
    const search = (this.$(".bar input")?.value || "").trim().toLowerCase();
    const shown = tracked ? this._shown : "active";
    const all = tracked ? this.trackedRows(live) : { active: this.liveRows(), inactive: [] };
    const rows = all[shown].filter((row) => !search || this.searchText(row).includes(search));
    this.showRows(rows);
    this.showLive();

    const total = (list) => list.reduce((sum, row) => sum + row.count, 0);
    const tabs = this.$(".tabs");
    if (tabs) tabs.hidden = !tracked;
    for (const button of this.shadowRoot.querySelectorAll(".tab")) {
      const { tab: id } = button.dataset;
      button.setAttribute("aria-selected", String(id === shown));
      button.querySelector("span").textContent = id === "active" ? total(all.active) : all.inactive.length;
    }
    const counter = this.$(".count");
    if (counter) {
      counter.hidden = tracked;
      counter.textContent = blocked ? "" : t("devices", { count: total(rows) });
    }

    const empty = this.$(".empty");
    empty.hidden = rows.length > 0;
    empty.textContent = tracked
      ? (shown === "active" && this._error) ||
        t(search ? "bluetooth_no_match" : shown === "inactive" ? "no_inactive" : live ? "no_active" : "bluetooth_waiting")
      : blocked || this._error || t(search ? "bluetooth_no_match" : "bluetooth_waiting");
    const note = this.$(".note-bar");
    const help = !blocked && { missing: "macwho_missing", old: "macwho_old", failed: "macwho_failed" }[this._macwho];
    note.hidden = !help;
    const text = help
      ? `${esc(t(help))}${this._macwho === "failed" ? "" : ` <a target="_blank" rel="noopener noreferrer" href="${MACWHO_DOCS}">${esc(t("macwho_how"))} ↗</a>`}` : "";
    if (this._note !== text) note.innerHTML = this._note = text;
  }

  /** The signal changes all the time, so it's written without redrawing the row. */
  showLive() {
    for (const element of this.shadowRoot.querySelectorAll("[data-live]")) {
      const ads = element.dataset.live.split(" ").map((address) => this._ads.get(address)).filter(Boolean);
      if (!ads.length) continue;
      const [signal, seen] = element.children;
      const best = t("signal", { count: Math.round(Math.max(...ads.map((ad) => ad.signal))) });
      if (signal.textContent !== best) signal.textContent = best;
      if (!seen) continue;
      const text = ago(Math.max(...ads.map((ad) => ad.heard)) * 1000);
      if (seen.textContent !== text) seen.textContent = text;
    }
    for (const element of this.shadowRoot.querySelectorAll("[data-seen]")) {
      const ad = this._ads.get(element.dataset.seen);
      const text = ad ? ago(ad.heard * 1000) : "";
      if (text && element.textContent !== text) element.textContent = text;
    }
  }

  searchText({ followed, kind, group }) {
    const said = (item) => [item.name, item.own_name, item.mac, item.type, ...item.types, typeText(item), item.vendor, item.services];
    return [
      ...(followed ? said(followed) : []), ...(kind ? said(kind) : []),
      ...group.flatMap((ad) => [ad.name, ad.address, typeText(ad), ...ad.companies, ...ad.numbers, ...ad.messages.flatMap((m) =>
        [m.id, m.name, m.type, m.status, macwhoText(m.status), macwhoText(m.message)]), shortValues(ad)]),
    ].join(" ").toLowerCase();
  }

  live(group) {
    return `data-live="${esc(group.map((ad) => ad.address).join(" "))}"`;
  }

  facts(ad) {
    return bluetoothFacts(ad, [], `<dt>${esc(t("fact_seen"))}</dt><dd data-seen="${esc(ad.address)}"></dd>`);
  }

  /** The details of a device that is only counted. A name makes tracking follow it. */
  countedFacts(ad) {
    if (!this._entities.bluetooth_devices.length) return this.facts(ad);
    const device = { mac: ad.address, name: "Unknown Device" };
    return this.facts(ad) + this.actions(device, { ignore: false, note: t("address_may_change") });
  }

  arrow() {
    return `<span class="arrow" data-show="${esc(t("show"))}" data-hide="${esc(t("hide"))}"></span>`;
  }

  member(ad) {
    return (
      `<div class="member" data-mac="${esc(ad.address)}"><div class="row"><span><span class="mono">${esc(ad.address)}</span>` +
      [ad.statuses.map(macwhoText).join(", "), shortValues(ad)].filter(Boolean).map((line) => `<div class="sub">${esc(line)}</div>`).join("") +
      "</span>" +
      `<span class="sub" ${this.live([ad])}><span></span> · <span></span></span></div>` +
      this.details(ad.address, this.arrow(), this.countedFacts(ad)) +
      "</div>"
    );
  }

  /** One row: a device, or how many there are of a kind. */
  device({ mac, group, followed, kind, count, counted }) {
    const [ad] = group;
    const single = Boolean(followed) || (group.length === 1 && !counted) || mac === ad?.address;
    const about = ad || kind || followed;
    const own = followed ? followed.own_name : about.name;
    // What the address says counts for one device, but not for a kind.
    const makers = ad && !ad.companies.length ? [companyText(ad.numbers.join(", "))] : ad?.companies;
    const companies = ad ? unique([...makers, single ? ad.vendor : ""]) : [companyText(about.vendor)];
    const named = followed && !isUnknown(followed) ? followed.name : "";
    const title = named || kindTitle(own, about, companies[0]);
    const type = typeText(about);
    const services = ad ? ad.services.join(", ") : kind?.services;
    const having = (status) => group.filter((one) => one.statuses.includes(status)).length;
    const statuses = unique(group.flatMap((one) => one.statuses))
      .map((status) => (having(status) === group.length ? macwhoText(status) : `${macwhoText(status)} (${having(status)})`));
    const lines = [named ? own : "", type, type ? "" : services, companies.filter((c) => c !== title).join(", "), statuses.join(", "),
      group.length === 1 ? shortValues(ad) : ""];
    const symbol = bluetoothIcon(...(followed ? [followed.type, named] : []), (about.types || []).join(" "), own);
    const isNew = followed?.first_seen && Date.now() - new Date(followed.first_seen) < DAY;
    return (
      `<div class="device" data-mac="${esc(mac)}" style="--c:${deviceColor({ vendor: companies[0], name: title })}"><div class="top">` +
      `<div class="pic">${icon(symbol)}</div>` +
      `<div class="info"><span class="name">${esc(title)}</span>` +
      (single || !count ? "" : `<span class="pill">${count}</span>`) +
      (isNew ? `<span class="pill new">${esc(t("new_badge"))}</span>` : "") +
      (followed && deviceType(followed) ? `<span class="pill">${esc(deviceType(followed))}</span>` : "") +
      lines.filter((line) => line && line !== title).map((line) => `<div class="sub">${esc(line)}</div>`).join("") +
      (single ? `<div class="sub mono">${esc(followed?.mac || ad.address)}</div>` : "") +
      `</div>${this.presence({ group, followed, kind })}</div>` +
      (followed ? this.actions(followed) : "") +
      (group.length
        ? this.details(
            `row ${mac}`,
            this.arrow(),
            single ? (counted ? this.countedFacts(ad) : this.facts(ad)) : `<div class="members">${group.map((one) => this.member(one)).join("")}</div>`
          )
        : "") +
      "</div>"
    );
  }

  /** The right side of a row. */
  presence({ group, followed, kind }) {
    if (followed) {
      const signal = group.length ? `<div class="sub" ${this.live(group)}><span></span></div>` : "";
      return this.status(followed).replace('class="status"', 'class="status followed"').replace('<div class="uptime"', `${signal}<div class="uptime"`);
    }
    if (group.length) return `<div class="status" ${this.live(group)}><span></span><div class="sub"></div></div>`;
    return `<div class="status">${kind?.last_seen ? esc(t("seen", { ago: ago(kind.last_seen) })) : ""}</div>`;
  }

  static getStubConfig() { useLanguage(); return { title: t("bluetooth") }; }
  static getConfigForm() {
    useLanguage();
    const tabs = ["active", "inactive"].map((value) => ({ value, label: t(value) }));
    return form([
      TITLE,
      { name: "default_tab", default: "active", selector: { select: { options: tabs } } },
      MAX_HEIGHT,
      { name: "min_signal", selector: { number: { min: -110, max: -30, mode: "box", unit_of_measurement: "dBm" } } },
      { name: "group", default: true, selector: { boolean: {} } },
      { name: "show_search", default: true, selector: { boolean: {} } },
      { name: "show_actions", default: true, selector: { boolean: {} } },
    ]);
  }
}

const LOG_EVERY = 60000; // the integration adds to the log every minute
const OLDER = 50; // how many more events the button shows

/**
 * Administrators see the log: every address that came or went, with its
 * details. Others, or if the log is off, see the activity from the sensor.
 */
class BluetoothActivityCard extends ActivityCard {
  static source = "bluetooth_activity";
  static css = `${ActivityCard.css}
    .bar { padding: 8px 16px; }
    input { width: 100%; box-sizing: border-box; font: inherit; font-size: 14px; padding: 7px 12px;
      color: var(--primary-text-color); background: color-mix(in srgb, var(--primary-text-color) 6%, transparent);
      border: 1px solid transparent; border-radius: 10px; }
    input::placeholder { color: var(--secondary-text-color); }
    details { grid-column: 1 / -1; min-width: 0; }
    summary { cursor: pointer; list-style: none; border-radius: 6px; width: fit-content; }
    summary::-webkit-details-marker { display: none; }
    .arrow { font-size: 11px; color: var(--secondary-text-color); }
    .arrow::before { content: attr(data-show) " ▾"; }
    details[open] > summary .arrow::before { content: attr(data-hide) " ▴"; }
    dl { display: grid; grid-template-columns: minmax(60px, 35%) minmax(0, 1fr); gap: 3px 14px; margin: 7px 0 0; }
    dt { color: var(--secondary-text-color); overflow-wrap: anywhere; }
    dd { margin: 0; overflow-wrap: anywhere; }
    .part { margin-top: 10px; font-size: 13px; }
    .older { display: block; margin: 0 auto; padding: 4px 12px 14px; color: var(--primary-color); font-size: 13px; font-weight: 500; }
    [hidden] { display: none !important; }
  `;

  layout() {
    this._open = this._open || new Set();
    // The entries from the log, or undefined to show the sensor's.
    this._log = undefined;
    this._more = false;
    this._search = "";
    return super.layout()
      .replace('<div class="list"', `<div class="bar" hidden><input type="search" maxlength="100" placeholder="${esc(t("search"))}" aria-label="${esc(t("search_devices"))}"></div><div class="list"`)
      .replace('<div class="events"></div>', `<div class="events"></div><button class="older" hidden>${esc(t("older"))}</button>`);
  }

  connectEvents(root) {
    root.querySelector(".older").addEventListener("click", () => this.ask(true));
    root.querySelector(".bar input").addEventListener("input", (event) => {
      this._search = event.target.value.trim();
      clearTimeout(this._typing);
      this._typing = setTimeout(() => this.ask(), 300);
    });
    // "toggle" doesn't bubble, so catch it on the way down.
    root.querySelector(".events").addEventListener("toggle", (event) => {
      const { key } = event.target.dataset;
      if (!event.target.isConnected || event.target.open === this._open.has(key)) return;
      if (event.target.open) this._open.add(key);
      else this._open.delete(key);
      this.render();
    }, true);
  }

  setConfig(config) {
    super.setConfig(config);
    if (this.isConnected) this.ask();
  }

  connectedCallback() {
    super.connectedCallback();
    this._ask = setInterval(() => { if (!document.hidden) this.ask(); }, LOG_EVERY);
    this.ask();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._ask);
    clearTimeout(this._typing);
  }

  set hass(hass) {
    const first = !this._hass;
    super.hass = hass;
    if (first && this.isConnected) this.ask();
  }

  /** Get the newest part of the log, or the part after what is shown. */
  async ask(older = false) {
    if (!this._hass?.user?.is_admin || !this._config) return;
    // Only the answer to the newest question counts.
    const asked = (this._asked = (this._asked || 0) + 1);
    const search = this._search;
    const last = older && this._log?.at(-1);
    try {
      const { on, entries, more } = await this._hass.callWS({
        type: "network_scanner/bluetooth/log", search,
        ...(last ? { limit: OLDER, before: last.id } : { limit: Math.min(200, Number(this._config.max_events ?? 30) || 200) }),
      });
      if (asked !== this._asked) return;
      const shown = search === this._searched ? this._log || [] : [];
      if (last) {
        this._log = [...shown, ...entries];
        this._more = more;
      } else {
        // Keep the older ones that were added with the button.
        const from = entries.at(-1)?.id;
        const rest = shown.some((entry) => entry.id === from) ? shown.filter((entry) => entry.id < from) : [];
        this._log = on ? [...entries, ...rest] : undefined;
        if (!rest.length) this._more = more;
      }
      this._searched = search;
    } catch (err) {
      if (asked !== this._asked) return;
      // Without an answer, keep what is shown: the sensor's activity at first.
    }
    this.render();
  }

  events(hass, source) {
    if (!this._log) return super.events(hass, source);
    return this._log.map(({ device, ...entry }) => ({
      ...entry, device, at: new Date(entry.time * 1000), mac: device.address, own_name: device.name,
      types: device.types, likely: device.likely, services: device.services.join(", "),
      vendor: device.companies.join(", ") || device.numbers.join(", ") || device.vendor,
    }));
  }

  nothing(hass, source) {
    return this._log && this._searched ? t("bluetooth_no_match") : super.nothing(hass, source);
  }

  update(hass, entities) {
    const focused = this.shadowRoot.activeElement?.closest("details")?.dataset.key;
    super.update(hass, entities);
    this.$(".bar").hidden = !this._log || this._config.show_search === false;
    this.$(".older").hidden = !this._log || !this._more;
    if (focused && !this.shadowRoot.activeElement) {
      this.$(`details[data-key="${CSS.escape(focused)}"] summary`)?.focus();
    }
  }

  /** What the log says about a device, below its event. */
  more({ id, device }) {
    if (!device) return "";
    const open = this._open.has(String(id));
    const [language, clock] = timeFormat(this._hass);
    const rows = [[t("fact_signal"), t("signal", { count: device.signal })]];
    if (device.heard) {
      rows.push([t("fact_seen"), new Date(device.heard * 1000).toLocaleString(language, { dateStyle: "medium", timeStyle: "medium", ...hours(clock) })]);
    }
    return `<details data-key="${id}"${open ? " open" : ""}><summary><span class="arrow" data-show="${esc(t("show"))}" data-hide="${esc(t("hide"))}"></span></summary>` +
      `${open ? bluetoothFacts(device, rows) : ""}</details>`;
  }

  describe(event) {
    const known = event.name && !isUnknown(event) ? event.name : "";
    // A count is about a kind, whose name is what the devices call themselves.
    const own = event.event === "count" ? "" : event.own_name;
    const company = companyText(event.vendor) || event.services || event.mac;
    const who = known || kindTitle(own, event, company);
    const [color, what] = EVENTS[event.event] || [event.to > event.from ? BLUE : GRAY];
    return {
      who, color,
      what: event.event === "count" ? `${event.from} → ${event.to}` : what ? t(what) : event.event,
      facts: unique([
        event.away ? t("away", { duration: duration(event.away) }) : "",
        event.stayed >= 60 ? t("stayed", { duration: duration(event.stayed) }) : "",
        known ? event.own_name : "", typeText(event), companyText(event.vendor), event.device?.address,
      ]).filter((fact) => fact !== who),
      more: this.more(event),
    };
  }

  problem() {
    return t(this._hass.config?.components?.includes("bluetooth") ? "bluetooth_tracking_off" : "bluetooth_missing");
  }

  static getStubConfig() { useLanguage(); return { title: t("bluetooth_activity") }; }
  static getConfigForm() {
    const { schema, computeHelper, ...rest } = super.getConfigForm();
    return {
      ...rest,
      schema: [...schema.filter((field) => field !== NETWORK), { name: "show_search", default: true, selector: { boolean: {} } }],
      computeHelper: (field) => (field.name === "max_events" ? t("help_log_events") : computeHelper(field)),
    };
  }
}

/* ---------- Settings form ---------- */

const TITLE = { name: "title", selector: { text: {} } };
const MAX_HEIGHT = { name: "max_height", selector: { number: { min: 0, max: 5000, step: 10, mode: "box", unit_of_measurement: "px" } } };
const NETWORK = { name: "network", selector: { device: { filter: { integration: "network_scanner" } } } };
const HELP = ["max_height", "min_signal", "show_tabs", "show_actions", "max_events", "network"];

const form = (schema) => ({
  schema,
  computeLabel: (field) => t(`label_${field.name}`),
  computeHelper: (field) => (HELP.includes(field.name) ? t(`help_${field.name}`) : undefined),
});

/* ---------- Registration ---------- */

const CARDS = [
  ["network-scanner-summary-card", SummaryCard, "summary_card"],
  ["network-scanner-devices-card", DevicesCard, "devices_card"],
  ["network-scanner-activity-card", ActivityCard, "activity_card"],
  ["network-scanner-bluetooth-card", BluetoothCard, "bluetooth_card"],
  ["network-scanner-bluetooth-activity-card", BluetoothActivityCard, "bluetooth_activity_card"],
];

// Which cards to suggest when someone picks one of the integration's entities.
const SUGGEST = {
  "network-scanner-summary-card": ["devices", "inactive_devices", "last_scan", "last_activity", "scan_now"],
  "network-scanner-devices-card": ["devices", "inactive_devices"],
  "network-scanner-activity-card": ["last_activity"],
  "network-scanner-bluetooth-card": ["bluetooth_devices", "bluetooth_kind"],
  "network-scanner-bluetooth-activity-card": ["bluetooth_activity"],
};

/** Is Bluetooth set up? If Home Assistant doesn't say, offer the card: it explains itself. */
const hasBluetooth = async () => {
  try {
    const { conn } = await window.hassConnection;
    return (await conn.sendMessagePromise({ type: "get_config" })).components.includes("bluetooth");
  } catch {
    return true;
  }
};

window.customCards = window.customCards || [];
for (const [type, card, key] of CARDS) {
  // After an update an open page can load a second version; the first one stays.
  if (customElements.get(type)) continue;
  customElements.define(type, card);
  const entry = {
    type,
    // Read when the card picker opens: the language isn't known yet when this loads.
    get name() { useLanguage(); return t(key); },
    get description() { useLanguage(); return t(`${key}_about`); },
    preview: true, documentationURL: DOCS,
    getEntitySuggestion: (hass, entityId) => {
      const entity = hass.entities?.[entityId];
      return entity?.platform === "network_scanner" && SUGGEST[type].includes(entity.translation_key)
        ? { config: { type: `custom:${type}`, ...card.getStubConfig() } }
        : null;
    },
  };
  if (![BluetoothCard, BluetoothActivityCard].includes(card)) window.customCards.push(entry);
  else hasBluetooth().then((yes) => { if (yes) window.customCards.push(entry); });
}

import gi
import datetime
import json
import os
import locale

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Pango

# Próba ustawienia polskiej lokalizacji
try:
    locale.setlocale(locale.LC_TIME, 'pl_PL.utf8')
except locale.Error:
    print("Info: Nie udało się ustawić polskiej lokalizacji, używam systemowej.")

DATA_FILE = os.path.expanduser("~/Documents/finanse_data.json")

class FinanceApp(Gtk.Window):
    def __init__(self):
        super().__init__(title="Mini Arkusz: Zysk/Strata (Dark Mode) 📈")
                
        katalog_skryptu = os.path.dirname(os.path.abspath(__file__))
        sciezka_do_ikony = os.path.join(katalog_skryptu, "KD_ikona.svg")
        print(f"Szukam ikony tutaj: {sciezka_do_ikony}")
        try:
            self.set_icon_from_file(sciezka_do_ikony)
        except Exception as e:
            print(f"BŁĄD: Nie udało się wczytać ikony! {e}")
        self.set_border_width(10)
        self.set_default_size(900, 750)
        self.set_position(Gtk.WindowPosition.CENTER)

        self.current_rate = 0.86

        # --- Główny Kontener ---
        main_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(main_vbox)

        self.apply_css()

        # --- Sekcja 1: Dodawanie ---
        input_frame = Gtk.Frame(label="Aktualizuj stan portfela")
        input_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        input_box.set_border_width(15)
        input_frame.add(input_box)

        self.amount_entry = Gtk.Entry()
        self.amount_entry.set_placeholder_text("Nowa wartość portfela ($)")
        self.amount_entry.connect("activate", self.on_add_clicked)
        
        add_btn = Gtk.Button(label="Dodaj wpis")
        add_btn.get_style_context().add_class("suggested-action")
        add_btn.connect("clicked", self.on_add_clicked)

        input_box.pack_start(self.amount_entry, True, True, 0)
        input_box.pack_start(add_btn, False, False, 0)

        main_vbox.pack_start(input_frame, False, False, 0)

        # --- Sekcja 2: Tabela ---
        self.list_store = Gtk.ListStore(str, str, float, str, str)
        
        self.tree_view = Gtk.TreeView(model=self.list_store)
        self.tree_view.set_grid_lines(Gtk.TreeViewGridLines.BOTH)

        self.add_column("Data 📅", 0)
        self.add_column("Czas ⌚", 1)
        self.add_column("Wartość USD 💵", 3, color_col=4)

        scrolled_window = Gtk.ScrolledWindow()
        scrolled_window.set_vexpand(True)
        scrolled_window.add(self.tree_view)
        
        main_vbox.pack_start(scrolled_window, True, True, 0)

        # --- Sekcja 3: Akcje ---
        action_box = Gtk.Box(spacing=10)
        delete_btn = Gtk.Button(label="Usuń zaznaczone 🗑️")
        delete_btn.get_style_context().add_class("destructive-action")
        delete_btn.connect("clicked", self.on_delete_clicked)
        
        autosave_label = Gtk.Label(label="💾 Auto-zapis aktywny")
        autosave_label.get_style_context().add_class("dim-label")

        action_box.pack_start(delete_btn, False, False, 0)
        action_box.pack_end(autosave_label, False, False, 0)
        
        main_vbox.pack_start(action_box, False, False, 0)

        # --- Sekcja 4: Zysk / Strata (Grid) ---
        stats_frame = Gtk.Frame(label="Zysk / Strata (PnL)")
        
        self.stats_grid = Gtk.Grid()
        self.stats_grid.set_column_spacing(30)
        self.stats_grid.set_row_spacing(10)
        self.stats_grid.set_border_width(20)
        stats_frame.add(self.stats_grid)

        # Nagłówki
        headers = ["Okres", "Zmiana USD ($)", "Zmiana EUR (€)"]
        for i, text in enumerate(headers):
            label = Gtk.Label(label=f"<b>{text}</b>")
            label.set_use_markup(True)
            label.set_alignment(0.5, 0.5)
            self.stats_grid.attach(label, i, 0, 1, 1)
        
        self.stats_grid.attach(Gtk.HSeparator(), 0, 1, 3, 1)

        # Wiersze statystyk
        self.labels_map = {} 
        periods = ["Dziś (24h)", "Ten Tydzień", "Ten Miesiąc", "Całkowity (Total)"]
        
        for row_idx, period in enumerate(periods, start=2):
            # Nazwa okresu
            lbl_name = Gtk.Label(label=period)
            lbl_name.set_alignment(0, 0.5)
            self.stats_grid.attach(lbl_name, 0, row_idx, 1, 1)
            
            # Wartość USD
            lbl_usd = Gtk.Label(label="-")
            lbl_usd.set_alignment(1, 0.5)
            self.stats_grid.attach(lbl_usd, 1, row_idx, 1, 1)
            
            # Wartość EUR
            lbl_eur = Gtk.Label(label="-")
            lbl_eur.set_alignment(1, 0.5)
            self.stats_grid.attach(lbl_eur, 2, row_idx, 1, 1)

            self.labels_map[period] = (lbl_name, lbl_usd, lbl_eur)

        # Separator dolny i Kurs
        sep_bottom = Gtk.HSeparator()
        self.stats_grid.attach(sep_bottom, 0, 10, 3, 1) 

        rate_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        rate_label = Gtk.Label(label="Kurs wymiany:")
        
        adjustment = Gtk.Adjustment(value=self.current_rate, lower=0.01, upper=10.0, step_increment=0.01, page_increment=0.1)
        self.rate_spin = Gtk.SpinButton(adjustment=adjustment, climb_rate=0.01, digits=2)
        self.rate_spin.connect("value-changed", self.on_rate_changed)

        rate_box.pack_start(rate_label, False, False, 0)
        rate_box.pack_start(self.rate_spin, False, False, 0)
        
        self.stats_grid.attach(rate_box, 2, 11, 1, 1)

        # Info o aktualnym stanie
        self.current_balance_label = Gtk.Label(label="Obecny stan: $0.00")
        self.current_balance_label.set_alignment(0, 0.5)
        self.stats_grid.attach(self.current_balance_label, 0, 11, 2, 1)

        main_vbox.pack_start(stats_frame, False, False, 0)

        self.load_data()
        self.update_statistics()

    def add_column(self, title, column_id, color_col=None):
        renderer = Gtk.CellRendererText()
        column = Gtk.TreeViewColumn(title, renderer, text=column_id)
        if color_col is not None:
            column.add_attribute(renderer, "foreground", color_col)
            renderer.set_property("weight", Pango.Weight.BOLD)
        column.set_sort_column_id(column_id)
        self.tree_view.append_column(column)

    def get_day_night_emoji(self, hour):
        if 6 <= hour < 20: return "☀️ Dzień"
        return "🌙 Noc"

    def on_add_clicked(self, widget):
        amount_text = self.amount_entry.get_text()
        try:
            amount_float = float(amount_text.replace(',', '.'))
        except ValueError:
            return

        now = datetime.datetime.now()
        date_str = now.strftime("%Y-%m-%d (%A)")
        time_emoji = self.get_day_night_emoji(now.hour)
        time_str = f"{now.strftime('%H:%M:%S')} {time_emoji}"

        # Kolor na liście (porównanie do poprzedniego wpisu)
        color = "white" # Domyślny dla dark mode (lub systemowy, ale tutaj ustawimy neutralny)
        if len(self.list_store) > 0:
            previous = self.list_store[0][2]
            if amount_float > previous: color = "#4CAF50" # Jasny zielony
            elif amount_float < previous: color = "#FF5252" # Jasny czerwony
        
        self.list_store.prepend([date_str, time_str, amount_float, f"${amount_float:.2f}", color])
        
        self.amount_entry.set_text("")
        self.update_statistics()
        self.save_data()
        self.amount_entry.grab_focus()

    def on_rate_changed(self, widget):
        self.current_rate = self.rate_spin.get_value()
        self.update_statistics()
        self.save_data()

    def on_delete_clicked(self, widget):
        selection = self.tree_view.get_selection()
        model, treeiter = selection.get_selected()
        if treeiter:
            dialog = Gtk.MessageDialog(transient_for=self, flags=0, message_type=Gtk.MessageType.QUESTION,
                buttons=Gtk.ButtonsType.OK_CANCEL, text="Usunąć pozycję?")
            if dialog.run() == Gtk.ResponseType.OK:
                model.remove(treeiter)
                self.update_statistics()
                self.save_data()
            dialog.destroy()

    def get_reference_value(self, target_date_start):
        """
        Szuka ostatniej wartości SPRZED daty target_date_start.
        Jeśli nie znajdzie (brak historii sprzed tej daty), zwraca najstarszą wartość Z TEGO okresu.
        """
        last_seen_value = None
        
        # Iterujemy od najnowszych (0) do najstarszych
        for row in self.list_store:
            val = row[2]
            date_str = row[0][:10] # YYYY-MM-DD
            try:
                row_date = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
                
                # Jeśli data wiersza jest mniejsza niż start okresu, to jest to nasze zamknięcie poprzedniego okresu
                if row_date < target_date_start:
                    return val # Znalazłem cenę z "wczoraj" / "poprzedniego tygodnia"
                
                # Jeśli data jest >= start okresu, zapamiętujemy tę wartość jako potencjalną "cenę otwarcia"
                last_seen_value = val
                
            except ValueError:
                continue
                
        # Jeśli przeszliśmy całą listę i nie znaleźliśmy nic starszego,
        # zwracamy najstarszą wartość jaką widzieliśmy w tym okresie (czyli cenę otwarcia)
        return last_seen_value

    def update_statistics(self):
        if len(self.list_store) == 0:
            return

        # 1. Pobierz aktualną wartość (najnowszy wpis)
        current_val = self.list_store[0][2]
        
        # Wyświetl obecny stan
        current_eur = current_val * self.current_rate
        self.current_balance_label.set_markup(f"Obecny stan: <b>${current_val:.2f}</b> (~€{current_eur:.2f})")

        # 2. Ustal daty graniczne
        today = datetime.date.today()
        # Początek tygodnia (Poniedziałek)
        start_of_week = today - datetime.timedelta(days=today.weekday())
        # Początek miesiąca
        start_of_month = today.replace(day=1)

        # 3. Pobierz wartości odniesienia (Base)
        base_today = self.get_reference_value(today)
        base_week = self.get_reference_value(start_of_week)
        base_month = self.get_reference_value(start_of_month)
        
        # Całkowity (bierzemy ostatni element listy - najstarszy)
        base_total = None
        iter_last = self.list_store.get_iter_first()
        count = 0
        while iter_last:
            count += 1
            if count == len(self.list_store): # To jest ostatni element
                 base_total = self.list_store.get_value(iter_last, 2)
            iter_last = self.list_store.iter_next(iter_last)
        if base_total is None: base_total = current_val # Jeśli tylko 1 wpis

        # 4. Oblicz delty i wyświetl
        scenarios = [
            ("Dziś (24h)", base_today),
            ("Ten Tydzień", base_week),
            ("Ten Miesiąc", base_month),
            ("Całkowity (Total)", base_total)
        ]

        for period_name, base_val in scenarios:
            lbl_name, lbl_usd, lbl_eur = self.labels_map[period_name]
            
            if base_val is None:
                # Brak danych dla okresu - ukrywamy lub zerujemy
                lbl_usd.set_text("-")
                lbl_eur.set_text("-")
                continue

            diff_usd = current_val - base_val
            diff_eur = diff_usd * self.current_rate

            self.format_diff_label(lbl_usd, diff_usd, "$")
            self.format_diff_label(lbl_eur, diff_eur, "€")

    def format_diff_label(self, label, value, symbol):
        color = "#aaaaaa" # Szary (brak zmian)
        sign = ""
        if value > 0:
            color = "#4CAF50" # Zielony (jasny dla dark mode)
            sign = "+"
        elif value < 0:
            color = "#FF5252" # Czerwony (jasny dla dark mode)
            # minus jest dodawany automatycznie przez formatowanie liczby, ale PnL ładniej wygląda z jawnym znakiem
        
        label.set_markup(f"<span foreground='{color}'><b>{sign}{value:.2f}{symbol}</b></span>")

    def save_data(self):
        data_to_save = {"rate": self.current_rate, "entries": []}
        for row in self.list_store:
            data_to_save["entries"].append({
                "date": row[0], "time": row[1], "amount": row[2], "color": row[4]
            })
        try:
            with open(DATA_FILE, 'w') as f:
                json.dump(data_to_save, f, indent=4)
        except Exception:
            pass

    def load_data(self):
        if not os.path.exists(DATA_FILE): return
        try:
            with open(DATA_FILE, 'r') as f:
                data = json.load(f)
                if "rate" in data:
                    self.current_rate = data["rate"]
                    self.rate_spin.set_value(self.current_rate)
                
                entries = data.get("entries", []) if isinstance(data, dict) else data
                if isinstance(entries, list):
                    # Przywracamy dane w odwrotnej kolejności
                    for item in entries:
                        color = item.get("color", "white")
                        self.list_store.append([
                            item["date"], item["time"], item["amount"],
                            f"${item['amount']:.2f}", color
                        ])
        except Exception as e:
            print(f"Error loading: {e}")

    def apply_css(self):
        # CSS pod Dark Mode
        css = b"""
        .dim-label { color: #888; font-size: 11px; }
        """
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

if __name__ == "__main__":
    win = FinanceApp()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
import gi
import datetime
import json
import os
import locale

gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, Pango

# Próba ustawienia polskiej lokalizacji dla dat
try:
    locale.setlocale(locale.LC_TIME, 'pl_PL.utf8')
except locale.Error:
    print("Info: Nie udało się ustawić polskiej lokalizacji, używam systemowej.")

DATA_FILE = "finanse_data.json"

class FinanceApp(Gtk.Window):
    def __init__(self):
        super().__init__(title="Mini Arkusz Finansowy v3 🚀")
        self.set_border_width(10)
        self.set_default_size(800, 600)
        self.set_position(Gtk.WindowPosition.CENTER)

        # Domyślny kurs
        self.current_rate = 0.86

        # --- Główny Kontener ---
        main_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(main_vbox)

        self.apply_css()

        # --- Sekcja 1: Dodawanie wpisów ---
        input_frame = Gtk.Frame(label="Dodaj nową pozycję")
        input_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        input_box.set_border_width(15)
        input_frame.add(input_box)

        self.amount_entry = Gtk.Entry()
        self.amount_entry.set_placeholder_text("Kwota w USD ($)")
        self.amount_entry.connect("activate", self.on_add_clicked) # Enter zatwierdza
        
        add_btn = Gtk.Button(label="Dodaj")
        add_btn.get_style_context().add_class("suggested-action")
        add_btn.connect("clicked", self.on_add_clicked)

        input_box.pack_start(self.amount_entry, True, True, 0)
        input_box.pack_start(add_btn, False, False, 0)

        main_vbox.pack_start(input_frame, False, False, 0)

        # --- Sekcja 2: Tabela (TreeView) ---
        self.list_store = Gtk.ListStore(str, str, float, str, str)
        
        self.tree_view = Gtk.TreeView(model=self.list_store)
        self.tree_view.set_grid_lines(Gtk.TreeViewGridLines.BOTH)

        self.add_column("Data 📅", 0)
        self.add_column("Czas ⌚", 1)
        self.add_column("Kwota USD 💵", 3, color_col=4)

        scrolled_window = Gtk.ScrolledWindow()
        scrolled_window.set_vexpand(True)
        scrolled_window.add(self.tree_view)
        
        main_vbox.pack_start(scrolled_window, True, True, 0)

        # --- Sekcja 3: Przyciski Akcji ---
        action_box = Gtk.Box(spacing=10)
        delete_btn = Gtk.Button(label="Usuń zaznaczone 🗑️")
        delete_btn.get_style_context().add_class("destructive-action")
        delete_btn.connect("clicked", self.on_delete_clicked)
        
        autosave_label = Gtk.Label(label="💾 Auto-zapis aktywny")
        autosave_label.get_style_context().add_class("dim-label")

        action_box.pack_start(delete_btn, False, False, 0)
        action_box.pack_end(autosave_label, False, False, 0)
        
        main_vbox.pack_start(action_box, False, False, 0)

        # --- Sekcja 4: Panel Podsumowania i Kursu ---
        summary_frame = Gtk.Frame()
        summary_frame.get_style_context().add_class("summary-box")
        summary_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        summary_box.set_border_width(15)
        summary_frame.add(summary_box)

        # Wiersz z sumami
        sums_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=20)
        
        self.total_usd_label = Gtk.Label()
        self.total_usd_label.set_alignment(0, 0.5)
        
        self.last_eur_label = Gtk.Label() # Zmiana nazwy zmiennej dla jasności
        self.last_eur_label.set_alignment(0, 0.5)

        sums_box.pack_start(self.total_usd_label, True, True, 0)
        sums_box.pack_start(self.last_eur_label, True, True, 0)
        
        # Wiersz ze zmianą kursu
        rate_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        rate_label = Gtk.Label(label="Aktualny kurs USD->EUR:")
        
        adjustment = Gtk.Adjustment(value=self.current_rate, lower=0.01, upper=10.0, step_increment=0.01, page_increment=0.1)
        self.rate_spin = Gtk.SpinButton(adjustment=adjustment, climb_rate=0.01, digits=2)
        self.rate_spin.connect("value-changed", self.on_rate_changed)

        rate_box.pack_end(self.rate_spin, False, False, 0)
        rate_box.pack_end(rate_label, False, False, 0)

        summary_box.pack_start(sums_box, False, False, 0)
        summary_box.pack_start(Gtk.HSeparator(), False, False, 0)
        summary_box.pack_start(rate_box, False, False, 0)

        main_vbox.pack_start(summary_frame, False, False, 0)

        self.load_data()
        self.update_totals()

    def add_column(self, title, column_id, color_col=None):
        renderer = Gtk.CellRendererText()
        column = Gtk.TreeViewColumn(title, renderer, text=column_id)
        if color_col is not None:
            column.add_attribute(renderer, "foreground", color_col)
            renderer.set_property("weight", Pango.Weight.BOLD)
        
        column.set_sort_column_id(column_id)
        self.tree_view.append_column(column)

    def get_day_night_emoji(self, hour):
        if 6 <= hour < 20:
            return "☀️ Dzień"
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

        # Logika kolorów (porównanie do poprzedniego szczytu)
        color = "black"
        if len(self.list_store) > 0:
            previous_top_amount = self.list_store[0][2]
            if amount_float > previous_top_amount:
                color = "#2E8B57" # Zielony
            elif amount_float < previous_top_amount:
                color = "#CD5C5C" # Czerwony
        
        self.list_store.prepend([
            date_str, 
            time_str, 
            amount_float, 
            f"${amount_float:.2f}",
            color
        ])
        
        self.amount_entry.set_text("")
        self.update_totals()
        self.save_data()
        self.amount_entry.grab_focus()

    def on_rate_changed(self, widget):
        self.current_rate = self.rate_spin.get_value()
        self.update_totals()
        self.save_data()

    def on_delete_clicked(self, widget):
        selection = self.tree_view.get_selection()
        model, treeiter = selection.get_selected()
        
        if treeiter is None:
            return

        dialog = Gtk.MessageDialog(
            transient_for=self,
            flags=0,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.OK_CANCEL,
            text="Usunąć pozycję?"
        )
        response = dialog.run()
        dialog.destroy()
        
        if response == Gtk.ResponseType.OK:
            model.remove(treeiter)
            self.update_totals()
            self.save_data()

    def update_totals(self):
        # 1. Suma całkowita USD (wszystkie pozycje)
        total_usd = 0.0
        for row in self.list_store:
            total_usd += row[2]

        # 2. Ostatni wpis w EUR (tylko wiersz 0, czyli najnowszy)
        last_entry_eur = 0.0
        if len(self.list_store) > 0:
            # Pobieramy kwotę z pierwszego wiersza (najnowszego)
            last_usd = self.list_store[0][2]
            last_entry_eur = last_usd * self.current_rate

        self.total_usd_label.set_markup(f"<span size='x-large'>Suma USD: <b>${total_usd:.2f}</b></span>")
        
        # Zmiana etykiety na 'Ostatni w EURO'
        self.last_eur_label.set_markup(f"<span size='x-large' foreground='#4CAF50'>Ostatni w EURO: <b>€{last_entry_eur:.2f}</b></span>")

    def save_data(self):
        data_to_save = {
            "rate": self.current_rate,
            "entries": []
        }
        for row in self.list_store:
            data_to_save["entries"].append({
                "date": row[0],
                "time": row[1],
                "amount": row[2],
                "color": row[4]
            })
            
        try:
            with open(DATA_FILE, 'w') as f:
                json.dump(data_to_save, f, indent=4)
        except Exception as e:
            print(f"Błąd auto-zapisu: {e}")

    def load_data(self):
        if not os.path.exists(DATA_FILE):
            return
        try:
            with open(DATA_FILE, 'r') as f:
                data = json.load(f)
                if "rate" in data:
                    self.current_rate = data["rate"]
                    self.rate_spin.set_value(self.current_rate)

                if "entries" in data:
                    entries = data["entries"] if isinstance(data["entries"], list) else []
                    # Ponieważ lista w pliku jest posortowana od najnowszych,
                    # a my używamy prepend w metodzie add, przy ładowaniu musimy użyć append,
                    # żeby zachować kolejność (góra = najnowsze).
                    for item in entries:
                        color = item.get("color", "black")
                        self.list_store.append([
                            item["date"],
                            item["time"],
                            item["amount"],
                            f"${item['amount']:.2f}",
                            color
                        ])
                # Obsługa starego formatu
                elif isinstance(data, list):
                     for item in data:
                        self.list_store.append([
                            item["date"], item["time"], item["amount"],
                            f"${item['amount']:.2f}", "black"
                        ])

        except Exception as e:
            print(f"Błąd ładowania danych: {e}")

    def apply_css(self):
        css_provider = Gtk.CssProvider()
        css = b"""
        .summary-box { background-color: #f5f5f5; border-top: 1px solid #ddd; }
        .dim-label { color: #aaa; font-size: 10px; }
        """
        css_provider.load_from_data(css)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css_provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

if __name__ == "__main__":
    win = FinanceApp()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
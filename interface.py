import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import threading
import queue
import json

from simulation import run_simulation, LOG_BATCH_SIZE
from plots import plot_simulation_results


class SimulationApp:
    def __init__(self, master):
        self.master = master
        self.master.title("Симулятор роботи ресторану швидкого харчування")
        self.master.geometry("1400x950")
        self.log_queue = queue.Queue()
        self.simulation_running = False

        self.params_frame = ttk.LabelFrame(self.master, text="Параметри симуляції", padding=10)
        self.params_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)
        self.results_frame = ttk.Frame(self.master, padding=10)
        self.results_frame.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=10, pady=10)

        self.param_notebook = ttk.Notebook(self.params_frame)
        self.param_notebook.pack(expand=True, fill=tk.BOTH)
        self.tab_main = ttk.Frame(self.param_notebook, padding=10)
        self.tab_kitchen = ttk.Frame(self.param_notebook, padding=10)
        self.tab_failures = ttk.Frame(self.param_notebook, padding=10)
        self.tab_schedule = ttk.Frame(self.param_notebook, padding=10)
        self.param_notebook.add(self.tab_main, text='Основні')
        self.param_notebook.add(self.tab_kitchen, text='Кухня')
        self.param_notebook.add(self.tab_failures, text='Збої')
        self.param_notebook.add(self.tab_schedule, text='Розклад')
        self.param_widgets = {}
        self.schedule_widgets = []
        self._create_main_params_tab()
        self._create_kitchen_params_tab()
        self._create_failures_tab()
        self._create_schedule_tab()

        self.file_button_frame = ttk.Frame(self.params_frame)
        self.file_button_frame.pack(fill=tk.X, pady=5)

        self.load_json_button = ttk.Button(self.file_button_frame, text="Завантажити JSON",
                                           command=self.load_params_from_json)
        self.load_json_button.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 5))

        self.save_json_button = ttk.Button(self.file_button_frame, text="Зберегти JSON",
                                           command=self.save_params_to_json)
        self.save_json_button.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(5, 0))

        self.run_button = ttk.Button(self.params_frame, text="Запустити симуляцію", command=self.run_simulation_thread)
        self.run_button.pack(pady=10, fill=tk.X)
        self.status_label = ttk.Label(self.params_frame, text="Готовий до роботи.")
        self.status_label.pack(pady=5)

        self.stats_frame = ttk.LabelFrame(self.results_frame, text="Результати моделювання", padding=10)
        self.stats_frame.pack(fill=tk.X, pady=(0, 10))

        self.results_notebook = ttk.Notebook(self.results_frame)
        self.results_notebook.pack(expand=True, fill=tk.BOTH)
        self.tab_plots = ttk.Frame(self.results_notebook)
        self.tab_log = ttk.Frame(self.results_notebook)
        self.results_notebook.add(self.tab_plots, text='Графіки')
        self.results_notebook.add(self.tab_log, text='Лог подій')

        # Створюємо фігуру та полотно тут, щоб передавати їх у функцію побудови
        self.fig, self.axes = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self.tab_plots)
        self.canvas.get_tk_widget().pack(expand=True, fill=tk.BOTH)

        self.log_text = scrolledtext.ScrolledText(self.tab_log, wrap=tk.WORD, state='disabled', font=("Courier New", 9))
        self.log_text.pack(expand=True, fill=tk.BOTH)

    def _create_widget(self, parent, name, text, default_val, row):
        label = ttk.Label(parent, text=text)
        label.grid(row=row, column=0, sticky=tk.W, pady=2)
        entry = ttk.Entry(parent, width=12)
        entry.grid(row=row, column=1, sticky=tk.W, pady=2)
        entry.insert(0, str(default_val))
        self.param_widgets[name] = entry

    def _create_main_params_tab(self):
        self._create_widget(self.tab_main, 'num_kiosks', 'К-ть кас:', 26, 0)
        self._create_widget(self.tab_main, 'max_queue_tolerance', 'Поріг черги:', 60, 1)
        self._create_widget(self.tab_main, 'kiosk_service_time_mean', 'Сер. час на касі (хв):', 1.5, 2)
        self._create_widget(self.tab_main, 'kiosk_service_time_std', 'Відхилення часу на касі:', 0.4, 3)
        ttk.Separator(self.tab_main, orient='horizontal').grid(row=4, columnspan=2, sticky='ew', pady=10)
        self._create_widget(self.tab_main, 'sim_duration_hours', 'Тривалість (год):', 16, 5)
        self._create_widget(self.tab_main, 'start_time_hour', 'Година початку:', 7, 6)
        self._create_widget(self.tab_main, 'random_seed', 'Зерно випадковості:', 345, 7)

    def _create_kitchen_params_tab(self):
        ttk.Label(self.tab_kitchen, text="Кількість станцій:", font=('Helvetica', 10, 'bold')).grid(row=0, columnspan=2,
                                                                                                    sticky='w',
                                                                                                    pady=(0, 5))
        self._create_widget(self.tab_kitchen, 'kitchen_fry_stations', 'Смаження:', 5, 1)
        self._create_widget(self.tab_kitchen, 'kitchen_grill_stations', 'Гриль:', 7, 2)
        self._create_widget(self.tab_kitchen, 'kitchen_drink_stations', 'Напої:', 5, 3)
        self._create_widget(self.tab_kitchen, 'kitchen_assembly_stations', 'Збірка:', 8, 4)
        ttk.Separator(self.tab_kitchen, orient='horizontal').grid(row=5, columnspan=2, sticky='ew', pady=10)
        ttk.Label(self.tab_kitchen, text="Час на 1 позицію (хв):", font=('Helvetica', 10, 'bold')).grid(row=6,
                                                                                                        columnspan=2,
                                                                                                        sticky='w',
                                                                                                        pady=(0, 5))
        self._create_widget(self.tab_kitchen, 'fry_time_per_item', 'Смаження:', 0.8, 7)
        self._create_widget(self.tab_kitchen, 'grill_time_per_item', 'Гриль:', 1.0, 8)
        self._create_widget(self.tab_kitchen, 'drink_time_per_item', 'Напої:', 0.4, 9)
        self._create_widget(self.tab_kitchen, 'assembly_time_per_item', 'Збірка:', 0.5, 10)

    def _create_failures_tab(self):
        self._create_widget(self.tab_failures, 'kiosk_mttf', 'Сер. час до збою (хв):', 240, 0)
        ttk.Separator(self.tab_failures, orient='horizontal').grid(row=1, columnspan=2, sticky='ew', pady=10)
        ttk.Label(self.tab_failures, text="Причина", font=('Helvetica', 10, 'bold')).grid(row=2, column=0, sticky='w')
        ttk.Label(self.tab_failures, text="Час/Ймовір.", font=('Helvetica', 10, 'bold')).grid(row=2, column=1,
                                                                                              sticky='w')
        self._create_widget(self.tab_failures, 'repair_time_paper', 'Закінчився папір:', 5.0, 3)
        self._create_widget(self.tab_failures, 'prob_paper', '└ Ймовірність:', 0.50, 4)
        self._create_widget(self.tab_failures, 'repair_time_payment', 'Проблема з оплатою:', 15.0, 5)
        self._create_widget(self.tab_failures, 'prob_payment', '└ Ймовірність:', 0.25, 6)
        self._create_widget(self.tab_failures, 'repair_time_sensor', 'Несправність сенсора:', 20.0, 7)
        self._create_widget(self.tab_failures, 'prob_sensor', '└ Ймовірність:', 0.15, 8)
        self._create_widget(self.tab_failures, 'repair_time_software', 'Оновлення ПЗ:', 30.0, 9)
        self._create_widget(self.tab_failures, 'prob_software', '└ Ймовірність:', 0.10, 10)

    def _create_schedule_tab(self):
        ttk.Label(self.tab_schedule, text="Година", font=('Helvetica', 10, 'bold')).grid(row=0, column=0, padx=5)
        ttk.Label(self.tab_schedule, text="К-ть клієнтів", font=('Helvetica', 10, 'bold')).grid(row=0, column=1, padx=5)
        schedule_values = [95, 280, 250, 120, 125, 200, 250, 235, 165, 190, 220, 250, 220, 230, 170, 53]
        for i in range(16):
            hour_label_text = f"{7 + i:02d}:00-{(7 + i + 1):02d}:00"
            label = ttk.Label(self.tab_schedule, text=hour_label_text)
            label.grid(row=i + 1, column=0, sticky=tk.W)
            entry = ttk.Entry(self.tab_schedule, width=10)
            entry.grid(row=i + 1, column=1, sticky=tk.W)
            entry.insert(0, str(schedule_values[i]))
            self.schedule_widgets.append(entry)

    def run_simulation_thread(self):
        self.run_button.config(state=tk.DISABLED)
        self.load_json_button.config(state=tk.DISABLED)
        self.save_json_button.config(state=tk.DISABLED)
        self.status_label.config(text="Симуляція триває...")
        self.log_text.config(state='normal')
        self.log_text.delete('1.0', tk.END)
        self.log_text.config(state='disabled')
        while not self.log_queue.empty(): self.log_queue.get()
        self.simulation_running = True
        self.master.after(100, self._process_log_queue)
        threading.Thread(target=self.execute_simulation, daemon=True).start()

    def _process_log_queue(self):
        messages_to_process = []
        for _ in range(LOG_BATCH_SIZE):
            if not self.log_queue.empty():
                messages_to_process.append(self.log_queue.get_nowait())
            else:
                break
        if messages_to_process:
            self.log_text.config(state='normal')
            self.log_text.insert(tk.END, '\n'.join(messages_to_process) + '\n')
            self.log_text.config(state='disabled')
            self.log_text.see(tk.END)
        if self.simulation_running or not self.log_queue.empty():
            self.master.after(100, self._process_log_queue)

    def execute_simulation(self):
        try:
            params = self.collect_params()
            # Викликаємо імпортовану функцію
            results = run_simulation(params, self.log_queue)
            self.master.after(0, self.update_gui, results, params)
        except Exception as e:
            self.master.after(0, lambda: messagebox.showerror("Помилка", f"Помилка під час симуляції: {e}"))
            self.master.after(0, self.simulation_finished, False)

    def collect_params(self):
        params = {name: float(widget.get()) for name, widget in self.param_widgets.items()}
        for key in ['num_kiosks', 'max_queue_tolerance', 'sim_duration_hours', 'start_time_hour', 'random_seed',
                    'kitchen_fry_stations', 'kitchen_grill_stations', 'kitchen_drink_stations',
                    'kitchen_assembly_stations']:
            params[key] = int(params[key])
        params['failure_reasons'] = [
            ("Закінчився папір", params.pop('repair_time_paper'), params.pop('prob_paper')),
            ("Проблема з оплатою", params.pop('repair_time_payment'), params.pop('prob_payment')),
            ("Несправність сенсора", params.pop('repair_time_sensor'), params.pop('prob_sensor')),
            ("Оновлення ПЗ", params.pop('repair_time_software'), params.pop('prob_software'))
        ]
        schedule_values = [int(w.get()) for w in self.schedule_widgets]
        params['schedule'] = []
        for i, val in enumerate(schedule_values):
            start_h = params['start_time_hour'] + i
            end_h = start_h + 1
            params['schedule'].append((f"{start_h:02d}:00", f"{end_h:02d}:00", val))
        return params

    def update_gui(self, stats, params):
        self.update_stats_display(stats)
        # Викликаємо імпортовану функцію для побудови графіків
        plot_simulation_results(self.fig, self.axes, self.canvas, stats, params)
        self.simulation_finished(True)

    def simulation_finished(self, success):
        self.simulation_running = False
        self.run_button.config(state=tk.NORMAL)
        self.load_json_button.config(state=tk.NORMAL)
        self.save_json_button.config(state=tk.NORMAL)
        self.status_label.config(text="Симуляція успішно завершена." if success else "Готовий до роботи.")
        self.log_queue.put("--- СИМУЛЯЦІЯ ЗАВЕРШЕНА ---")

    def _get_stats_metrics(self, stats):
        if not stats or stats['customers_served'] == 0:
            return {
                "Обслуговано:": "N/A", "Втрачено:": "N/A", "% втрат:": "N/A",
                "Сер. очікування (каса):": "N/A", "Макс. очікування (каса):": "N/A",
                "Сер. очікування (їжа):": "N/A", "Макс. очікування (їжа):": "N/A",
                "Сер. загальний час:": "N/A", "Макс. загальний час:": "N/A",
            }

        total_arrivals = stats['customers_served'] + stats['customers_lost']
        loss_percentage = (stats['customers_lost'] / total_arrivals * 100) if total_arrivals > 0 else 0
        return {
            "Обслуговано:": stats['customers_served'],
            "Втрачено:": stats['customers_lost'],
            "% втрат:": f"{loss_percentage:.2f}%",
            "Сер. очікування (каса):": f"{np.mean(stats['wait_times_kiosk']):.2f} хв",
            "Макс. очікування (каса):": f"{np.max(stats['wait_times_kiosk']):.2f} хв",
            "Сер. очікування (їжа):": f"{np.mean(stats['food_wait_times']):.2f} хв",
            "Макс. очікування (їжа):": f"{np.max(stats['food_wait_times']):.2f} хв",
            "Сер. загальний час:": f"{np.mean(stats['total_times_in_system']):.2f} хв",
            "Макс. загальний час:": f"{np.max(stats['total_times_in_system']):.2f} хв",
        }

    def update_stats_display(self, stats):
        for widget in self.stats_frame.winfo_children():
            widget.destroy()

        metrics = self._get_stats_metrics(stats)

        for i, (text, value) in enumerate(metrics.items()):
            ttk.Label(self.stats_frame, text=text, font=('Helvetica', 10, 'bold')).grid(row=i // 3,
                                                                                        column=(i % 3) * 2,
                                                                                        sticky=tk.W)
            ttk.Label(self.stats_frame, text=str(value)).grid(row=i // 3,
                                                              column=(i % 3) * 2 + 1,
                                                              sticky=tk.W, padx=5)

    # --- Функції JSON (без змін) ---

    def load_params_from_json(self):
        filepath = filedialog.askopenfilename(
            title="Завантажити параметри з JSON",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not filepath:
            return

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                params = json.load(f)
            self._update_widgets_from_params(params)
            self.status_label.config(text="Параметри завантажено.")
        except Exception as e:
            messagebox.showerror("Помилка завантаження", f"Не вдалося завантажити файл: {e}")

    def _update_widgets_from_params(self, params):
        # Оновлення простих полів
        for name, widget in self.param_widgets.items():
            if name in params:
                widget.delete(0, tk.END)
                widget.insert(0, str(params[name]))

        # Оновлення полів збоїв (вони мають префікси)
        if 'failure_reasons' in params:
            failure_map = {
                "Закінчився папір": ('repair_time_paper', 'prob_paper'),
                "Проблема з оплатою": ('repair_time_payment', 'prob_payment'),
                "Несправність сенсора": ('repair_time_sensor', 'prob_sensor'),
                "Оновлення ПЗ": ('repair_time_software', 'prob_software'),
            }
            for reason_name, repair_time, prob in params['failure_reasons']:
                if reason_name in failure_map:
                    time_key, prob_key = failure_map[reason_name]
                    self.param_widgets[time_key].delete(0, tk.END)
                    self.param_widgets[time_key].insert(0, str(repair_time))
                    self.param_widgets[prob_key].delete(0, tk.END)
                    self.param_widgets[prob_key].insert(0, str(prob))

        # Оновлення розкладу
        if 'schedule' in params and len(params['schedule']) == len(self.schedule_widgets):
            for i, schedule_entry in enumerate(params['schedule']):
                # schedule_entry виглядає як ["07:00", "08:00", 95]
                customers_count = schedule_entry[2]
                self.schedule_widgets[i].delete(0, tk.END)
                self.schedule_widgets[i].insert(0, str(customers_count))

    def save_params_to_json(self):
        filepath = filedialog.asksaveasfilename(
            title="Зберегти параметри у JSON",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if not filepath:
            return

        try:
            params = self.collect_params()
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(params, f, indent=4, ensure_ascii=False)
            self.status_label.config(text="Параметри збережено.")
        except Exception as e:
            messagebox.showerror("Помилка збереження", f"Не вдалося зберегти файл: {e}")
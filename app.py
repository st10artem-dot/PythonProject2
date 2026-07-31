import customtkinter as ctk
import threading
from tkinter import messagebox
import copy
from main import OzonAPI, OzonClient, OzonCalculator, init_json


class OzonCalculatorGUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("🔍 Ozon Калькулятор")
        self.geometry("1400x800")

        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color="#1C1F23")

        # Инициализация API
        self.ozon_api = OzonAPI()
        self.all_comissions = init_json()

        # Данные текущего поиска
        self.current_account = None
        self.current_sku = None
        self.current_attributes = None
        self.current_category_tree = None
        self.current_prices = None
        self.current_ozon_client = None
        self.current_calculator = None

        # Исходные данные
        self.original_net_price = None
        self.original_sale_price = None

        # Переменные для ручного ввода
        self.manual_net_price_var = ctk.StringVar()
        self.manual_sale_price_var = ctk.StringVar()

        # Настройки
        self.tax_rate_var = ctk.StringVar(value="6")
        self.acquiring_rate_var = ctk.StringVar(value="1.5")
        self.fbs_processing_var = ctk.StringVar(value="10")
        self.last_mile_var = ctk.StringVar(value="25")
        self.fbo_markup_percent_var = ctk.StringVar(value="8")
        self.use_fbo_markup_var = ctk.BooleanVar(value=True)

        # Ручная комиссия (теперь всегда используется, убрал чекбокс)
        self.commission_percent_var = ctk.StringVar(value="31")  # фикс 31% по умолчанию
        self.commission_fbo_var = ctk.StringVar(value="31")  # для FBO
        self.commission_fbs_var = ctk.StringVar(value="31")  # для FBS

        # Целевая маржа (желаемая прибыль)
        self.target_fbo_percent_var = ctk.StringVar()
        self.target_fbo_rub_var = ctk.StringVar()
        self.target_fbs_percent_var = ctk.StringVar()
        self.target_fbs_rub_var = ctk.StringVar()

        # Ручная логистика
        self.use_manual_logistics_var = ctk.BooleanVar(value=False)
        self.manual_logistics_min_var = ctk.StringVar(value="0")
        self.manual_logistics_max_var = ctk.StringVar(value="0")

        self.create_ui()

    def safe_float(self, value, default=0):
        """Безопасное преобразование в float"""
        if value is None:
            return default
        try:
            return float(value)
        except (ValueError, TypeError):
            return default

    def create_ui(self):
        main_container = ctk.CTkFrame(self, fg_color="#1C1F23")
        main_container.pack(fill="both", expand=True, padx=20, pady=20)

        self.create_search_panel(main_container)

        content_frame = ctk.CTkFrame(main_container, fg_color="#1C1F23")
        content_frame.pack(fill="both", expand=True, pady=10)

        self.create_info_panel(content_frame)
        self.create_calculator_panel(content_frame)

    def create_search_panel(self, parent):
        search_frame = ctk.CTkFrame(parent, fg_color="#20365D", corner_radius=8)
        search_frame.pack(fill="x", pady=(0, 10))

        inner_frame = ctk.CTkFrame(search_frame, fg_color="transparent")
        inner_frame.pack(fill="x", padx=15, pady=10)

        sku_frame = ctk.CTkFrame(inner_frame, fg_color="transparent")
        sku_frame.pack(side="left")

        ctk.CTkLabel(sku_frame, text="SKU:", font=ctk.CTkFont(size=14, weight="bold")).pack(side="left", padx=(0, 10))

        self.sku_entry = ctk.CTkEntry(sku_frame, placeholder_text="Введите SKU", width=200, font=ctk.CTkFont(size=14))
        self.sku_entry.pack(side="left", padx=(0, 10))
        self.sku_entry.bind('<Return>', lambda e: self.start_search())

        self.paste_btn = ctk.CTkButton(sku_frame, text="📋 Вставить", command=self.paste_from_clipboard, width=100,
                                       height=35, fg_color="#2b2b2b", hover_color="#3b3b3b")
        self.paste_btn.pack(side="left")

        self.search_btn = ctk.CTkButton(sku_frame, text="🚀 ОБНОВИТЬ", command=self.start_search, width=120, height=35)
        self.search_btn.pack(side="left", padx=(10, 10))

        status_frame = ctk.CTkFrame(inner_frame, fg_color="transparent")
        status_frame.pack(side="right", expand=True, fill="x", padx=(20, 0))

        self.status_label = ctk.CTkLabel(status_frame, text="Готов к работе", font=ctk.CTkFont(size=12))
        self.status_label.pack(side="right")

        self.progress = ctk.CTkProgressBar(search_frame, height=4)
        self.progress.pack(fill="x", padx=15, pady=(0, 10))
        self.progress.set(0)

    def create_info_panel(self, parent):
        info_frame = ctk.CTkFrame(parent, fg_color="#262D3A", corner_radius=8)
        info_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(info_frame, text="📦 Информация о товаре", font=ctk.CTkFont(size=14, weight="bold"),
                     fg_color="#20365D", height=35, corner_radius=8).pack(fill="x", pady=(0, 10))

        self.info_text = ctk.CTkTextbox(info_frame, font=ctk.CTkFont(size=12), border_width=0, fg_color="#1C1F23")
        self.info_text.pack(fill="both", expand=True, padx=10, pady=10)
        self.info_text.insert("1.0", "Введите SKU и нажмите 'ОБНОВИТЬ'")
        self.info_text.configure(state="disabled")

    def create_calculator_panel(self, parent):
        calc_frame = ctk.CTkFrame(parent, fg_color="#262D3A", corner_radius=8)
        calc_frame.pack(side="left", fill="both", expand=True)

        ctk.CTkLabel(calc_frame, text="🧮 Калькулятор Unit-экономики", font=ctk.CTkFont(size=14, weight="bold"),
                     fg_color="#20365D", height=35, corner_radius=8).pack(fill="x", pady=(0, 10))

        self.create_settings_panel(calc_frame)

        columns_frame = ctk.CTkFrame(calc_frame, fg_color="transparent")
        columns_frame.pack(fill="both", expand=True, pady=10)

        # FBO
        fbo_frame = ctk.CTkFrame(columns_frame, fg_color="transparent")
        fbo_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))

        ctk.CTkLabel(fbo_frame, text="📊 РАСЧЕТ FBO", font=ctk.CTkFont(size=13, weight="bold"), fg_color="#20365D",
                     height=30, corner_radius=6).pack(fill="x", pady=(0, 5))

        # КП руб FBO
        self.fbo_kp_rub_label = ctk.CTkLabel(
            fbo_frame,
            text="КП руб: -",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbo_kp_rub_label.pack(fill="x", pady=(2, 2))

        # КП % FBO
        self.fbo_kp_percent_label = ctk.CTkLabel(
            fbo_frame,
            text="КП %:   -",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbo_kp_percent_label.pack(fill="x", pady=(2, 2))

        # Закуп FBO
        self.fbo_purchase_label = ctk.CTkLabel(
            fbo_frame,
            text="закуп: -",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbo_purchase_label.pack(fill="x", pady=(2, 2))

        # Цена продажи FBO
        self.fbo_sale_label = ctk.CTkLabel(
            fbo_frame,
            text="цена продажи: -",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbo_sale_label.pack(fill="x", pady=(2, 2))

        # Отступ снизу
        ctk.CTkLabel(fbo_frame, text="", height=5).pack(fill="x")

        # Основной текстовый блок
        self.fbo_text = ctk.CTkTextbox(fbo_frame, font=ctk.CTkFont(size=11), border_width=0, fg_color="#1C1F23",
                                       height=350)
        self.fbo_text.pack(fill="both", expand=True)
        self.fbo_text.insert("1.0", "Данные появятся после поиска товара...")
        self.fbo_text.configure(state="disabled")

        # FBS
        fbs_frame = ctk.CTkFrame(columns_frame, fg_color="transparent")
        fbs_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))

        ctk.CTkLabel(fbs_frame, text="📊 РАСЧЕТ FBS", font=ctk.CTkFont(size=13, weight="bold"), fg_color="#20365D",
                     height=30, corner_radius=6).pack(fill="x", pady=(0, 5))

        # КП руб FBS
        self.fbs_kp_rub_label = ctk.CTkLabel(
            fbs_frame,
            text="КП руб: -",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbs_kp_rub_label.pack(fill="x", pady=(2, 2))

        # КП % FBS
        self.fbs_kp_percent_label = ctk.CTkLabel(
            fbs_frame,
            text="КП %:   -",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbs_kp_percent_label.pack(fill="x", pady=(2, 2))

        # Закуп FBS
        self.fbs_purchase_label = ctk.CTkLabel(
            fbs_frame,
            text="закуп: -",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbs_purchase_label.pack(fill="x", pady=(2, 2))

        # Цена продажи FBS
        self.fbs_sale_label = ctk.CTkLabel(
            fbs_frame,
            text="цена продажи: -",
            font=ctk.CTkFont(size=13, weight="bold"),
            text_color="white",
            anchor="center"
        )
        self.fbs_sale_label.pack(fill="x", pady=(2, 2))

        # Отступ снизу
        ctk.CTkLabel(fbs_frame, text="", height=5).pack(fill="x")

        # Основной текстовый блок
        self.fbs_text = ctk.CTkTextbox(fbs_frame, font=ctk.CTkFont(size=11), border_width=0, fg_color="#1C1F23",
                                       height=350)
        self.fbs_text.pack(fill="both", expand=True)
        self.fbs_text.insert("1.0", "Данные появятся после поиска товара...")
        self.fbs_text.configure(state="disabled")

    def create_settings_panel(self, parent):
        settings_frame = ctk.CTkFrame(parent, fg_color="#1C1F23", corner_radius=8)
        settings_frame.pack(fill="x", padx=10, pady=5)

        # Строка 1 - ручные цены
        row1 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(row1, text="Закупочная цена (₽):", width=140).pack(side="left")
        self.manual_net_entry = ctk.CTkEntry(row1, width=100, placeholder_text="авто",
                                             textvariable=self.manual_net_price_var)
        self.manual_net_entry.pack(side="left", padx=5)
        self.manual_net_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        ctk.CTkLabel(row1, text="Цена продажи (₽):", width=120).pack(side="left", padx=(20, 0))
        self.manual_sale_entry = ctk.CTkEntry(row1, width=100, placeholder_text="авто",
                                              textvariable=self.manual_sale_price_var)
        self.manual_sale_entry.pack(side="left", padx=5)
        self.manual_sale_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        # Строка 2 - налог, эквайринг, обработка FBS, последняя миля
        row2 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row2.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(row2, text="Налог (%):", width=80).pack(side="left")
        self.tax_entry = ctk.CTkEntry(row2, width=60, textvariable=self.tax_rate_var)
        self.tax_entry.pack(side="left", padx=5)
        self.tax_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        ctk.CTkLabel(row2, text="Эквайринг (%):", width=90).pack(side="left", padx=(10, 0))
        self.acquiring_entry = ctk.CTkEntry(row2, width=60, textvariable=self.acquiring_rate_var)
        self.acquiring_entry.pack(side="left", padx=5)
        self.acquiring_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        ctk.CTkLabel(row2, text="Обработка FBS (₽):", width=110).pack(side="left", padx=(10, 0))
        self.fbs_processing_entry = ctk.CTkEntry(row2, width=60, textvariable=self.fbs_processing_var)
        self.fbs_processing_entry.pack(side="left", padx=5)
        self.fbs_processing_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        ctk.CTkLabel(row2, text="Последняя миля (₽):", width=110).pack(side="left", padx=(10, 0))
        self.last_mile_entry = ctk.CTkEntry(row2, width=60, textvariable=self.last_mile_var)
        self.last_mile_entry.pack(side="left", padx=5)
        self.last_mile_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        # Строка 3 - наценка FBO
        row3 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row3.pack(fill="x", padx=10, pady=5)

        self.fbo_markup_check = ctk.CTkCheckBox(
            row3,
            text="Применять наценку к логистике FBO",
            variable=self.use_fbo_markup_var,
            command=self.recalculate
        )
        self.fbo_markup_check.pack(side="left")

        ctk.CTkLabel(row3, text="Наценка (%):", width=90).pack(side="left", padx=(10, 0))
        self.fbo_markup_percent_entry = ctk.CTkEntry(row3, width=60, textvariable=self.fbo_markup_percent_var)
        self.fbo_markup_percent_entry.pack(side="left", padx=5)
        self.fbo_markup_percent_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        # Строка 4 - ручная комиссия (теперь всегда активна, без чекбокса)
        row4 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row4.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(row4, text="💰 Комиссия Ozon (%):", font=ctk.CTkFont(weight="bold"), width=140).pack(side="left")

        ctk.CTkLabel(row4, text="FBO:", width=40).pack(side="left", padx=(10, 0))
        self.commission_fbo_entry = ctk.CTkEntry(row4, width=60, textvariable=self.commission_fbo_var)
        self.commission_fbo_entry.pack(side="left", padx=2)
        self.commission_fbo_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        ctk.CTkLabel(row4, text="FBS:", width=40).pack(side="left", padx=(10, 0))
        self.commission_fbs_entry = ctk.CTkEntry(row4, width=60, textvariable=self.commission_fbs_var)
        self.commission_fbs_entry.pack(side="left", padx=2)
        self.commission_fbs_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        # Строка 5 - ручная логистика
        row5 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row5.pack(fill="x", padx=10, pady=5)

        self.use_manual_logistics_check = ctk.CTkCheckBox(
            row5,
            text="Использовать ручную логистику",
            variable=self.use_manual_logistics_var,
            command=self.recalculate
        )
        self.use_manual_logistics_check.pack(side="left")

        ctk.CTkLabel(row5, text="Мин (₽):", width=70).pack(side="left", padx=(10, 0))
        self.manual_logistics_min_entry = ctk.CTkEntry(row5, width=80, textvariable=self.manual_logistics_min_var)
        self.manual_logistics_min_entry.pack(side="left", padx=2)
        self.manual_logistics_min_entry.bind('<KeyRelease>', lambda e: self.recalculate())

        ctk.CTkLabel(row5, text="Макс (₽):", width=70).pack(side="left", padx=(10, 0))
        self.manual_logistics_max_entry = ctk.CTkEntry(row5, width=80, textvariable=self.manual_logistics_max_var)
        self.manual_logistics_max_entry.pack(side="left", padx=2)

        # Строка 6 - целевая прибыль (желаемая КП)
        row6 = ctk.CTkFrame(settings_frame, fg_color="transparent")
        row6.pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(row6, text="🎯 Желаемая КП:", font=ctk.CTkFont(weight="bold")).pack(side="left", padx=(0, 10))

        # FBO
        ctk.CTkLabel(row6, text="FBO:", width=40).pack(side="left")
        self.target_fbo_rub_entry = ctk.CTkEntry(row6, width=80, placeholder_text="₽ (прибыль)",
                                                 textvariable=self.target_fbo_rub_var)
        self.target_fbo_rub_entry.pack(side="left", padx=2)
        self.target_fbo_percent_entry = ctk.CTkEntry(row6, width=80, placeholder_text="% (рентабельность)",
                                                     textvariable=self.target_fbo_percent_var)
        self.target_fbo_percent_entry.pack(side="left", padx=2)

        # FBS
        ctk.CTkLabel(row6, text="FBS:", width=40).pack(side="left", padx=(20, 0))
        self.target_fbs_rub_entry = ctk.CTkEntry(row6, width=80, placeholder_text="₽ (прибыль)",
                                                 textvariable=self.target_fbs_rub_var)
        self.target_fbs_rub_entry.pack(side="left", padx=2)
        self.target_fbs_percent_entry = ctk.CTkEntry(row6, width=80, placeholder_text="% (рентабельность)",
                                                     textvariable=self.target_fbs_percent_var)
        self.target_fbs_percent_entry.pack(side="left", padx=2)

        self.target_btn = ctk.CTkButton(row6, text="📈 Рассчитать цену", command=self.calculate_target_price, width=120)
        self.target_btn.pack(side="right", padx=10)

    def paste_from_clipboard(self):
        try:
            clipboard_text = self.clipboard_get()
            if clipboard_text.strip():
                self.sku_entry.delete(0, "end")
                self.sku_entry.insert(0, clipboard_text.strip())
                self.status_label.configure(text=f"Вставлен SKU: {clipboard_text}", text_color="green")
                self.after(2000, lambda: self.status_label.configure(text="Готов к работе", text_color="white"))
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось вставить из буфера: {e}")

    def start_search(self):
        sku = self.sku_entry.get().strip()
        if not sku:
            messagebox.showerror("Ошибка", "Введите SKU для поиска")
            return

        self.search_btn.configure(state="disabled")
        self.status_label.configure(text=f"Поиск SKU {sku}...", text_color="#FFA500")
        self.progress.start()

        thread = threading.Thread(target=self.search_sku_thread, args=(sku,))
        thread.daemon = True
        thread.start()

    def search_sku_thread(self, sku):
        try:
            result = self.ozon_api.find_sku_all(sku)

            if result is None:
                self.after(0, lambda: self.search_error(sku, "не найден ни в одном аккаунте"))
                return

            account = result['account']

            ozon_client = OzonClient(account, sku, self.ozon_api.req_api)

            category_tree = ozon_client.description_category_tree()
            attributes = ozon_client.product_info_attributes()
            offer_id = attributes['result'][0]['offer_id']
            prices = ozon_client.product_info_prices(offer_id)

            self.after(0, lambda: self.search_success(account, sku, ozon_client, category_tree, attributes, prices))

        except Exception as e:
            self.after(0, lambda: self.search_error(sku, str(e)))

    def search_success(self, account, sku, ozon_client, category_tree, attributes, prices):
        self.current_account = account
        self.current_sku = sku
        self.current_ozon_client = ozon_client
        self.current_category_tree = category_tree
        self.current_attributes = attributes
        self.current_prices = prices

        self.original_net_price = self.safe_float(prices['items'][0]['price'].get('net_price', 0))
        self.original_sale_price = self.safe_float(prices['items'][0]['price'].get('marketing_seller_price', 0))

        self.manual_net_price_var.set("")
        self.manual_sale_price_var.set("")

        self.update_info_display()
        self.calculate_and_display()

        self.search_btn.configure(state="normal")
        self.progress.stop()
        self.progress.set(1)
        self.status_label.configure(text=f"✅ Найден в аккаунте: {account['name']}", text_color="green")
        self.after(2000, lambda: self.progress.set(0))

    def search_error(self, sku, error_msg):
        self.search_btn.configure(state="normal")
        self.progress.stop()
        self.progress.set(0)

        error_text = f"Ошибка: SKU {sku} {error_msg}"
        self.status_label.configure(text=error_text, text_color="red")

        self.info_text.configure(state="normal")
        self.info_text.delete("1.0", "end")
        self.info_text.insert("1.0", error_text)
        self.info_text.configure(state="disabled")

    def update_info_display(self):
        if not self.current_attributes or not self.current_prices:
            return

        try:
            attr = self.current_attributes['result'][0]
            price_info = self.current_prices['items'][0]['price']

            height_cm = self.safe_float(attr.get('height', 0)) / 10
            width_cm = self.safe_float(attr.get('width', 0)) / 10
            depth_cm = self.safe_float(attr.get('depth', 0)) / 10
            weight_kg = self.safe_float(attr.get('weight', 0)) / 1000

            if weight_kg >= 35:
                oversized_notice = " ⚠️ КГТ (≥35кг)!"
            elif weight_kg >= 25:
                oversized_notice = " ⚠️ НЕГАБАРИТ (≥25кг)!"
            else:
                oversized_notice = ""

            name = attr.get('name', 'N/A')
            name_lines = []
            if len(name) > 80:
                words = name.split()
                current_line = ""
                for word in words:
                    if len(current_line + " " + word) <= 80:
                        current_line += (" " + word if current_line else word)
                    else:
                        name_lines.append(current_line)
                        current_line = word
                if current_line:
                    name_lines.append(current_line)
                name_display = name_lines[0] + "\n" + "\n".join([" " * 11 + line for line in name_lines[1:]])
            else:
                name_display = name

            info = f"""
        ИНФОРМАЦИЯ О ТОВАРЕ
        ───────────────────

        Аккаунт:    {self.current_account['name']}
        SKU:        {self.current_sku}
        Offer ID:   {attr.get('offer_id', 'N/A')}

        Название:   
        {name_display}

        ЦЕНЫ
        ───────────────────

        Закупочная цена:     {self.format_number(price_info.get('net_price', 0)):>10} ₽
        Цена продажи:        {self.format_number(price_info.get('marketing_seller_price', 0)):>10} ₽
        Базовая цена:        {self.format_number(price_info.get('price', 0)):>10} ₽

        ГАБАРИТЫ
        ───────────────────

        Высота:              {height_cm:>8.1f} см
        Ширина:              {width_cm:>8.1f} см
        Глубина:             {depth_cm:>8.1f} см
        Вес:                 {weight_kg:>8.1f} кг{oversized_notice}
        Объем в литрах:      {(height_cm * width_cm * depth_cm) / 1000:>8.2f} л.
            """

            self.info_text.configure(state="normal")
            self.info_text.delete("1.0", "end")
            self.info_text.insert("1.0", info)
            self.info_text.configure(state="disabled")

        except Exception as e:
            self.info_text.configure(state="normal")
            self.info_text.delete("1.0", "end")
            self.info_text.insert("1.0", f"Ошибка: {e}")
            self.info_text.configure(state="disabled")

    def get_current_prices_with_settings(self):
        """Получает цены с учетом ручного ввода и настроек"""
        import copy
        prices_data = copy.deepcopy(self.current_prices)

        manual_net = self.manual_net_price_var.get().strip()
        manual_sale = self.manual_sale_price_var.get().strip()

        if manual_net:
            prices_data['items'][0]['price']['net_price'] = self.safe_float(manual_net)
        if manual_sale:
            prices_data['items'][0]['price']['marketing_seller_price'] = self.safe_float(manual_sale)

        return prices_data

    def calculate_with_settings(self, prices_data):
        """Создает калькулятор с текущими настройками и возвращает результат"""
        tax_rate = self.safe_float(self.tax_rate_var.get(), 6) / 100
        acquiring_rate = self.safe_float(self.acquiring_rate_var.get(), 1.5) / 100
        fbs_processing = self.safe_float(self.fbs_processing_var.get(), 10)
        last_mille = self.safe_float(self.last_mile_var.get(), 25)
        use_fbo_markup = self.use_fbo_markup_var.get()
        fbo_markup_percent = self.safe_float(self.fbo_markup_percent_var.get(), 8) / 100 if use_fbo_markup else 0

        sale_price = self.safe_float(prices_data['items'][0]['price']['marketing_seller_price'])

        # Получаем AUP и логистику из калькулятора (без комиссии)
        calculator = OzonCalculator(
            prices_data,
            self.current_attributes,
            self.current_category_tree,
            self.all_comissions
        )

        result = calculator.get_full_calculation()

        # ========== ПЕРЕСЧИТЫВАЕМ АУП ВРУЧНУЮ ==========
        aup_data = self.all_comissions.get('aup_price', {})
        aup_cost = self.calculate_aup_by_price(sale_price, aup_data)
        # =============================================

        # Получаем негабарит из результата калькулятора
        oversized_processing_fee = result.get('oversized_processing_fee', 0)

        # Ручная комиссия
        commission_fbo = sale_price * (self.safe_float(self.commission_fbo_var.get(), 31) / 100)
        commission_fbs = sale_price * (self.safe_float(self.commission_fbs_var.get(), 31) / 100)

        # Ручная логистика
        use_manual_log = self.use_manual_logistics_var.get()
        if use_manual_log:
            logistics_min = self.safe_float(self.manual_logistics_min_var.get(), 0)
            logistics_max = self.safe_float(self.manual_logistics_max_var.get(), 0)
        else:
            logistics_min = self.safe_float(result.get('logistics_cost', {}).get('min', 0))
            logistics_max = self.safe_float(result.get('logistics_cost', {}).get('max', 0))

        # Формируем результат
        result['nalog'] = sale_price * tax_rate
        result['equaring_cost'] = sale_price * acquiring_rate
        result['shipment_processing_fbs'] = fbs_processing
        result['last_mille'] = last_mille
        result['logistic_markup_fbo'] = sale_price * fbo_markup_percent if use_fbo_markup else 0
        result['oversized_processing_fee'] = oversized_processing_fee  # Добавляем
        result['commission'] = {
            'FBO': commission_fbo,
            'FBS': commission_fbs
        }
        result['logistics_cost'] = {
            'min': logistics_min,
            'max': logistics_max
        }
        result['purchase_price'] = self.safe_float(result.get('purchase_price', 0))
        result['sale_price'] = sale_price
        result['aup_cost'] = aup_cost

        return result

    def calculate_aup_by_price(self, price, aup_data):
        """Пересчет АУП в зависимости от цены по правилам из aup.json"""
        for price_range, rate in aup_data.items():
            if price_range == "до 20000":
                if price <= 20000:
                    return round(price * rate, 2)
            elif price_range == "от 100000":
                if price >= 100000:
                    return round(price * rate, 2)
            else:
                # Формат: "от 20000-30000"
                import re
                numbers = re.findall(r'[\d\s]+', price_range)
                if len(numbers) >= 2:
                    min_price = float(numbers[0].replace(' ', ''))
                    max_price = float(numbers[1].replace(' ', ''))
                    if min_price <= price <= max_price:
                        return round(price * rate, 2)
        # Если ничего не подошло, возвращаем 6%
        return round(price * 0.06, 2)

    def calculate_and_display(self):
        logistics_source = "🔧 РУЧНАЯ" if self.use_manual_logistics_var.get() else "📊 АВТО"

        if not all([self.current_prices, self.current_attributes, self.current_category_tree]):
            return

        try:
            prices_data = self.get_current_prices_with_settings()
            result = self.calculate_with_settings(prices_data)

            sale_price = result['sale_price']
            purchase_price = result['purchase_price']

            commission_fbo = result['commission']['FBO']
            commission_fbs = result['commission']['FBS']

            logistics_min = result['logistics_cost']['min']
            logistics_max = result['logistics_cost']['max']

            aup = result['aup_cost']
            equaring = result['equaring_cost']
            nalog = result['nalog']
            fbs_processing = result['shipment_processing_fbs']
            last_mille = result['last_mille']
            fbo_markup = result['logistic_markup_fbo']
            oversized_fee = result.get('oversized_processing_fee', 0)  # Добавляем
            weight_kg = result.get('weight_kg', 0)  # Добавляем вес

            # Для отображения сообщения о негабарите
            oversized_text = f"\n       Обработка негабарита (≥25кг):   {self.format_number(oversized_fee)} ₽" if oversized_fee > 0 else ""

            profit_fbo_min = sale_price - purchase_price - commission_fbo - logistics_min - aup - equaring - nalog - fbo_markup - last_mille - oversized_fee
            profit_fbo_max = sale_price - purchase_price - commission_fbo - logistics_max - aup - equaring - nalog - fbo_markup - last_mille - oversized_fee

            margin_fbo_min = (profit_fbo_min / sale_price * 100) if sale_price > 0 else 0
            margin_fbo_max = (profit_fbo_max / sale_price * 100) if sale_price > 0 else 0

            profit_fbs_min = sale_price - purchase_price - commission_fbs - logistics_min - aup - equaring - nalog - fbs_processing - last_mille - oversized_fee
            profit_fbs_max = sale_price - purchase_price - commission_fbs - logistics_max - aup - equaring - nalog - fbs_processing - last_mille - oversized_fee

            margin_fbs_min = (profit_fbs_min / sale_price * 100) if sale_price > 0 else 0
            margin_fbs_max = (profit_fbs_max / sale_price * 100) if sale_price > 0 else 0

            commission_rate_fbo = (commission_fbo / sale_price * 100) if sale_price > 0 else 0
            commission_rate_fbs = (commission_fbs / sale_price * 100) if sale_price > 0 else 0
            aup_rate = (aup / sale_price * 100) if sale_price > 0 else 0
            acquiring_rate = (equaring / sale_price * 100) if sale_price > 0 else 0
            tax_rate = (nalog / sale_price * 100) if sale_price > 0 else 0
            fbo_markup_rate = (fbo_markup / sale_price * 100) if sale_price > 0 else 0

            # Обновляем метки FBO
            self.fbo_kp_rub_label.configure(
                text=f"КП руб: {self.format_number(profit_fbo_min)} | {self.format_number(profit_fbo_max)} ₽"
            )
            self.fbo_kp_percent_label.configure(
                text=f"КП %:   {self.format_number(margin_fbo_min)}% | {self.format_number(margin_fbo_max)}%"
            )
            self.fbo_purchase_label.configure(text=f"закуп: {self.format_number(purchase_price)} ₽")
            self.fbo_sale_label.configure(text=f"цена продажи: {self.format_number(sale_price)} ₽")

            # Обновляем метки FBS
            self.fbs_kp_rub_label.configure(
                text=f"КП руб: {self.format_number(profit_fbs_min)} | {self.format_number(profit_fbs_max)} ₽"
            )
            self.fbs_kp_percent_label.configure(
                text=f"КП %:   {self.format_number(margin_fbs_min)}% | {self.format_number(margin_fbs_max)}%"
            )
            self.fbs_purchase_label.configure(text=f"закуп: {self.format_number(purchase_price)} ₽")
            self.fbs_sale_label.configure(text=f"цена продажи: {self.format_number(sale_price)} ₽")

            # Текст для FBO (только расходы)
            fbo_text = f"""
        📉 РАСХОДЫ
        ──────────────────────────────────

           Комиссия (рук. {commission_rate_fbo:.1f}%):           {self.format_number(commission_fbo)} ₽
           Логистика {logistics_source}:                    {self.format_number(logistics_min)} - {self.format_number(logistics_max)} ₽
           Наценка FBO ({fbo_markup_rate:.1f}%):                   {self.format_number(fbo_markup)} ₽{oversized_text}
           АУП ({aup_rate:.1f}%):                            {self.format_number(aup)} ₽
           Эквайринг ({acquiring_rate:.1f}%):                    {self.format_number(equaring)} ₽
           Налог ({tax_rate:.1f}%):                          {self.format_number(nalog)} ₽
           Последняя миля:                                   {self.format_number(last_mille)} ₽
        """

            # Текст для FBS (только расходы)
            fbs_text = f"""
        📉 РАСХОДЫ
        ──────────────────────────────────

           Комиссия (рук. {commission_rate_fbs:.1f}%):           {self.format_number(commission_fbs)} ₽
           Логистика {logistics_source}:                    {self.format_number(logistics_min)} - {self.format_number(logistics_max)} ₽
           Последняя миля:                                   {self.format_number(last_mille)} ₽
           Обработка FBS:                                    {self.format_number(fbs_processing)} ₽{oversized_text}
           АУП ({aup_rate:.1f}%):                            {self.format_number(aup)} ₽
           Эквайринг ({acquiring_rate:.1f}%):                    {self.format_number(equaring)} ₽
           Налог ({tax_rate:.1f}%):                          {self.format_number(nalog)} ₽
        """

            self.update_fbo_text(fbo_text)
            self.update_fbs_text(fbs_text)

        except Exception as e:
            import traceback
            traceback.print_exc()
            error_msg = f"Ошибка расчета: {str(e)}"
            self.update_fbo_text(error_msg)
            self.update_fbs_text(error_msg)

    def update_fbo_text(self, text):
        self.fbo_text.configure(state="normal")
        self.fbo_text.delete("1.0", "end")
        self.fbo_text.insert("1.0", text)
        self.fbo_text.configure(state="disabled")

    def update_fbs_text(self, text):
        self.fbs_text.configure(state="normal")
        self.fbs_text.delete("1.0", "end")
        self.fbs_text.insert("1.0", text)
        self.fbs_text.configure(state="disabled")

    def recalculate(self):
        if not self.current_prices:
            messagebox.showwarning("Внимание", "Сначала найдите товар")
            return
        self.calculate_and_display()
        self.status_label.configure(text="Расчет обновлен", text_color="green")
        self.after(2000, lambda: self.status_label.configure(text="Готов к работе", text_color="white"))

    def calculate_target_price(self):
        """Поиск цены для желаемой КП - с учетом обработки негабарита"""
        if not self.current_prices:
            messagebox.showwarning("Внимание", "Сначала найдите товар")
            return

        target_fbo_percent = self.target_fbo_percent_var.get().strip()
        target_fbo_rub = self.target_fbo_rub_var.get().strip()
        target_fbs_percent = self.target_fbs_percent_var.get().strip()
        target_fbs_rub = self.target_fbs_rub_var.get().strip()

        if not any([target_fbo_percent, target_fbo_rub, target_fbs_percent, target_fbs_rub]):
            messagebox.showwarning("Внимание", "Введите желаемую КП для FBO или FBS (в рублях или процентах)")
            return

        # Получаем закупочную цену
        manual_net = self.manual_net_price_var.get().strip()
        if manual_net:
            purchase_price = self.safe_float(manual_net)
        else:
            purchase_price = self.safe_float(self.current_prices['items'][0]['price'].get('net_price', 0))

        # Получаем вес и определяем обработку негабарита
        weight_kg = self.safe_float(self.current_attributes['result'][0].get('weight', 0)) / 1000
        oversized_fee = 300 if weight_kg >= 25 else 0

        # Получаем комиссию
        commission_fbo_percent = self.safe_float(self.commission_fbo_var.get(), 31) / 100
        commission_fbs_percent = self.safe_float(self.commission_fbs_var.get(), 31) / 100

        # Получаем логистику МИН и МАКС при текущей цене
        import copy
        current_prices_data = self.get_current_prices_with_settings()
        current_result = self.calculate_with_settings(current_prices_data)

        logistics_min = current_result.get('logistics_cost', {}).get('min', 0)
        logistics_max = current_result.get('logistics_cost', {}).get('max', 0)

        # Процентные ставки (кроме АУП, его будем считать динамически)
        tax_rate = self.safe_float(self.tax_rate_var.get(), 6) / 100
        acquiring_rate = self.safe_float(self.acquiring_rate_var.get(), 1.5) / 100
        fbo_markup_rate = self.safe_float(self.fbo_markup_percent_var.get(),
                                          8) / 100 if self.use_fbo_markup_var.get() else 0

        # Получаем данные для расчета АУП
        aup_data = self.all_comissions.get('aup_price', {})

        result_text = "🎯 РЕЗУЛЬТАТЫ РАСЧЕТА ЦЕНЫ\n"
        result_text += f"─────────────────────────────────────────────────────────────\n"

        if oversized_fee > 0:
            result_text += f"\n⚠️ ТОВАР НЕГАБАРИТНЫЙ (вес {weight_kg:.1f} кг ≥ 25 кг)\n"
            result_text += f"   Добавлена плата за обработку негабарита: {oversized_fee} ₽\n"

        # ============ FBO ============
        if target_fbo_percent or target_fbo_rub:
            result_text += "\n📊 РАСЧЕТ FBO:\n"

            for log_name, logistics in [
                ('🔴 МАКС логистика', logistics_max),
                ('🟢 МИН логистика', logistics_min)
            ]:
                last_mille = self.safe_float(self.last_mile_var.get(), 25)

                # Функция для расчета АУП в зависимости от цены
                def get_aup_rate(price):
                    for price_range, rate in aup_data.items():
                        if price_range == "до 20000":
                            if price <= 20000:
                                return rate
                        elif price_range == "от 100000":
                            if price >= 100000:
                                return rate
                        else:
                            import re
                            numbers = re.findall(r'[\d\s]+', price_range)
                            if len(numbers) >= 2:
                                min_price = float(numbers[0].replace(' ', ''))
                                max_price = float(numbers[1].replace(' ', ''))
                                if min_price <= price <= max_price:
                                    return rate
                    return 0.06  # default 6%

                # Бинарный поиск цены (так как АУП зависит от цены)
                low_price = max(purchase_price, 1)
                high_price = max(purchase_price * 10, 10000)
                best_result = None

                for _ in range(50):
                    mid_price = (low_price + high_price) / 2

                    # Получаем АУП для текущей цены
                    aup_rate = get_aup_rate(mid_price)

                    # Сумма процентных расходов (с учетом динамического АУП)
                    total_percent_rates = commission_fbo_percent + acquiring_rate + tax_rate + aup_rate + fbo_markup_rate

                    # Фиксированные расходы (включая негабарит)
                    fixed_costs = purchase_price + logistics + last_mille + oversized_fee
                    denominator = 1 - total_percent_rates

                    if target_fbo_percent:
                        target_margin = self.safe_float(target_fbo_percent) / 100
                        denominator_with_target = 1 - total_percent_rates - target_margin

                        if denominator_with_target > 0:
                            price = fixed_costs / denominator_with_target
                        else:
                            price = None
                    else:
                        target_profit = self.safe_float(target_fbo_rub)
                        if denominator > 0:
                            price = (target_profit + fixed_costs) / denominator
                        else:
                            price = None

                    if price and price > 0:
                        # Проверяем, насколько близко мы к целевой цене
                        if abs(price - mid_price) < 0.5:
                            best_result = (mid_price, price)
                            break
                        elif mid_price < price:
                            low_price = mid_price
                        else:
                            high_price = mid_price
                    else:
                        break

                if best_result:
                    final_price = best_result[1]

                    # Пересчитываем финальные показатели
                    aup_rate_final = get_aup_rate(final_price)
                    total_percent_rates_final = commission_fbo_percent + acquiring_rate + tax_rate + aup_rate_final + fbo_markup_rate
                    fixed_costs = purchase_price + logistics + last_mille + oversized_fee

                    profit = final_price * (1 - total_percent_rates_final) - fixed_costs
                    margin = profit / final_price if final_price > 0 else 0

                    result_text += f"""

           {log_name} (логистика {logistics} ₽):

                  Цена продажи:          {self.format_number(final_price):>10} ₽

                  Прибыль (КП):          {self.format_number(profit):>10} ₽
                  Рентабельность (КП%):  {self.format_number(margin * 100):>10}%
                  АУП:                   {self.format_number(aup_rate_final * 100):>10}% ({self.format_number(final_price * aup_rate_final)} ₽)
        """
                else:
                    result_text += f"\n   {log_name}: Невозможно рассчитать\n"

        # ============ FBS ============
        if target_fbs_percent or target_fbs_rub:
            fbs_processing = self.safe_float(self.fbs_processing_var.get(), 10)
            last_mille = self.safe_float(self.last_mile_var.get(), 25)

            result_text += "\n📦 РАСЧЕТ FBS:\n"

            for log_name, logistics in [
                ('🔴 МАКС логистика', logistics_max),
                ('🟢 МИН логистика', logistics_min)
            ]:
                # Функция для расчета АУП в зависимости от цены
                def get_aup_rate(price):
                    for price_range, rate in aup_data.items():
                        if price_range == "до 20000":
                            if price <= 20000:
                                return rate
                        elif price_range == "от 100000":
                            if price >= 100000:
                                return rate
                        else:
                            import re
                            numbers = re.findall(r'[\d\s]+', price_range)
                            if len(numbers) >= 2:
                                min_price = float(numbers[0].replace(' ', ''))
                                max_price = float(numbers[1].replace(' ', ''))
                                if min_price <= price <= max_price:
                                    return rate
                    return 0.06  # default 6%

                # Бинарный поиск цены
                low_price = max(purchase_price, 1)
                high_price = max(purchase_price * 10, 10000)
                best_result = None

                for _ in range(50):
                    mid_price = (low_price + high_price) / 2

                    aup_rate = get_aup_rate(mid_price)
                    total_percent_rates = commission_fbs_percent + acquiring_rate + tax_rate + aup_rate
                    # Фиксированные расходы FBS (включая негабарит)
                    fixed_costs = purchase_price + logistics + fbs_processing + last_mille + oversized_fee
                    denominator = 1 - total_percent_rates

                    if target_fbs_percent:
                        target_margin = self.safe_float(target_fbs_percent) / 100
                        denominator_with_target = 1 - total_percent_rates - target_margin

                        if denominator_with_target > 0:
                            price = fixed_costs / denominator_with_target
                        else:
                            price = None
                    else:
                        target_profit = self.safe_float(target_fbs_rub)
                        if denominator > 0:
                            price = (target_profit + fixed_costs) / denominator
                        else:
                            price = None

                    if price and price > 0:
                        if abs(price - mid_price) < 0.5:
                            best_result = (mid_price, price)
                            break
                        elif mid_price < price:
                            low_price = mid_price
                        else:
                            high_price = mid_price
                    else:
                        break

                if best_result:
                    final_price = best_result[1]

                    aup_rate_final = get_aup_rate(final_price)
                    total_percent_rates_final = commission_fbs_percent + acquiring_rate + tax_rate + aup_rate_final
                    fixed_costs = purchase_price + logistics + fbs_processing + last_mille + oversized_fee

                    profit = final_price * (1 - total_percent_rates_final) - fixed_costs
                    margin = profit / final_price if final_price > 0 else 0

                    result_text += f"""

           {log_name} (логистика {logistics} ₽):

                  Цена продажи:          {self.format_number(final_price):>10} ₽

                  Прибыль (КП):          {self.format_number(profit):>10} ₽
                  Рентабельность (КП%):  {self.format_number(margin * 100):>10}%
                  АУП:                   {self.format_number(aup_rate_final * 100):>10}% ({self.format_number(final_price * aup_rate_final)} ₽)
        """
                else:
                    result_text += f"\n   {log_name}: Невозможно рассчитать\n"

        messagebox.showinfo("Целевая цена", result_text)

    def find_price_by_target_margin_fbo(self, purchase_price, target_percent=None, target_rub=None,
                                        logistics_type='avg', max_iterations=50):
        """Поиск цены для FBO по желаемой КП (прибыли) с учетом негабарита"""
        low_price = max(purchase_price, 1)
        high_price = max(purchase_price * 10, 10000)

        # Получаем вес и обработку негабарита
        weight_kg = self.safe_float(self.current_attributes['result'][0].get('weight', 0)) / 1000
        oversized_fee = 300 if weight_kg >= 25 else 0

        # Определяем наценку в зависимости от типа логистики
        if logistics_type == 'min':
            fbo_markup_percent = 0
        elif logistics_type == 'max':
            fbo_markup_percent = 8
        else:
            fbo_markup_percent = 4

        # Получаем текущую комиссию из полей ввода
        commission_percent = self.safe_float(self.commission_fbo_var.get(), 31) / 100

        for _ in range(max_iterations):
            mid_price = (low_price + high_price) / 2

            import copy
            test_prices = copy.deepcopy(self.current_prices)
            test_prices['items'][0]['price']['marketing_seller_price'] = mid_price
            test_prices['items'][0]['price']['net_price'] = purchase_price

            original_fbo_markup = self.fbo_markup_percent_var.get()
            original_use_markup = self.use_fbo_markup_var.get()

            self.fbo_markup_percent_var.set(str(fbo_markup_percent))
            self.use_fbo_markup_var.set(True)

            result = self.calculate_with_settings(test_prices)

            self.fbo_markup_percent_var.set(original_fbo_markup)
            self.use_fbo_markup_var.set(original_use_markup)

            commission = mid_price * commission_percent

            if logistics_type == 'min':
                logistics = result['logistics_cost']['min']
            elif logistics_type == 'max':
                logistics = result['logistics_cost']['max']
            else:
                logistics = (result['logistics_cost']['min'] + result['logistics_cost']['max']) / 2

            aup = result['aup_cost']
            equaring = result['equaring_cost']
            nalog = result['nalog']
            fbo_markup = result['logistic_markup_fbo']
            last_mille = self.safe_float(self.last_mile_var.get(), 25)

            profit = mid_price - purchase_price - commission - logistics - aup - equaring - nalog - fbo_markup - last_mille - oversized_fee
            margin = (profit / mid_price * 100) if mid_price > 0 else 0

            if target_percent is not None:
                if abs(margin - target_percent) < 0.1:
                    return {
                        'price': mid_price,
                        'profit': profit,
                        'margin': margin,
                        'markup_percent': fbo_markup_percent
                    }
                if margin < target_percent:
                    low_price = mid_price
                else:
                    high_price = mid_price
            else:  # target_rub
                if abs(profit - target_rub) < 1:
                    return {
                        'price': mid_price,
                        'profit': profit,
                        'margin': margin,
                        'markup_percent': fbo_markup_percent
                    }
                if profit < target_rub:
                    low_price = mid_price
                else:
                    high_price = mid_price

        final_price = (low_price + high_price) / 2

        import copy
        test_prices = copy.deepcopy(self.current_prices)
        test_prices['items'][0]['price']['marketing_seller_price'] = final_price
        test_prices['items'][0]['price']['net_price'] = purchase_price

        original_fbo_markup = self.fbo_markup_percent_var.get()
        original_use_markup = self.use_fbo_markup_var.get()

        self.fbo_markup_percent_var.set(str(fbo_markup_percent))
        self.use_fbo_markup_var.set(True)

        result = self.calculate_with_settings(test_prices)

        self.fbo_markup_percent_var.set(original_fbo_markup)
        self.use_fbo_markup_var.set(original_use_markup)

        commission = final_price * commission_percent
        if logistics_type == 'min':
            logistics = result['logistics_cost']['min']
        elif logistics_type == 'max':
            logistics = result['logistics_cost']['max']
        else:
            logistics = (result['logistics_cost']['min'] + result['logistics_cost']['max']) / 2

        aup = result['aup_cost']
        equaring = result['equaring_cost']
        nalog = result['nalog']
        fbo_markup = result['logistic_markup_fbo']
        last_mille = self.safe_float(self.last_mile_var.get(), 25)

        profit = final_price - purchase_price - commission - logistics - aup - equaring - nalog - fbo_markup - last_mille - oversized_fee
        margin = (profit / final_price * 100) if final_price > 0 else 0

        return {
            'price': final_price,
            'profit': profit,
            'margin': margin,
            'markup_percent': fbo_markup_percent
        }

    def find_price_by_target_margin_fbs(self, purchase_price, target_percent=None, target_rub=None,
                                        logistics_type='avg', max_iterations=50):
        """Поиск цены для FBS по желаемой КП (прибыли) с учетом негабарита"""
        low_price = max(purchase_price, 1)
        high_price = max(purchase_price * 10, 10000)

        # Получаем вес и обработку негабарита
        weight_kg = self.safe_float(self.current_attributes['result'][0].get('weight', 0)) / 1000
        oversized_fee = 300 if weight_kg >= 25 else 0

        # Получаем текущую комиссию из полей ввода
        commission_percent = self.safe_float(self.commission_fbs_var.get(), 31) / 100

        for _ in range(max_iterations):
            mid_price = (low_price + high_price) / 2

            import copy
            test_prices = copy.deepcopy(self.current_prices)
            test_prices['items'][0]['price']['marketing_seller_price'] = mid_price
            test_prices['items'][0]['price']['net_price'] = purchase_price

            result = self.calculate_with_settings(test_prices)

            commission = mid_price * commission_percent

            if logistics_type == 'min':
                logistics = result['logistics_cost']['min']
            elif logistics_type == 'max':
                logistics = result['logistics_cost']['max']
            else:
                logistics = (result['logistics_cost']['min'] + result['logistics_cost']['max']) / 2

            aup = result['aup_cost']
            equaring = result['equaring_cost']
            nalog = result['nalog']
            fbs_processing = result['shipment_processing_fbs']
            last_mille = result['last_mille']

            profit = mid_price - purchase_price - commission - logistics - aup - equaring - nalog - fbs_processing - last_mille - oversized_fee
            margin = (profit / mid_price * 100) if mid_price > 0 else 0

            if target_percent is not None:
                if abs(margin - target_percent) < 0.1:
                    return {
                        'price': mid_price,
                        'profit': profit,
                        'margin': margin
                    }
                if margin < target_percent:
                    low_price = mid_price
                else:
                    high_price = mid_price
            else:  # target_rub
                if abs(profit - target_rub) < 1:
                    return {
                        'price': mid_price,
                        'profit': profit,
                        'margin': margin
                    }
                if profit < target_rub:
                    low_price = mid_price
                else:
                    high_price = mid_price

        final_price = (low_price + high_price) / 2
        test_prices = copy.deepcopy(self.current_prices)
        test_prices['items'][0]['price']['marketing_seller_price'] = final_price
        test_prices['items'][0]['price']['net_price'] = purchase_price
        result = self.calculate_with_settings(test_prices)

        commission = final_price * commission_percent
        if logistics_type == 'min':
            logistics = result['logistics_cost']['min']
        elif logistics_type == 'max':
            logistics = result['logistics_cost']['max']
        else:
            logistics = (result['logistics_cost']['min'] + result['logistics_cost']['max']) / 2

        aup = result['aup_cost']
        equaring = result['equaring_cost']
        nalog = result['nalog']
        fbs_processing = result['shipment_processing_fbs']
        last_mille = result['last_mille']

        profit = final_price - purchase_price - commission - logistics - aup - equaring - nalog - fbs_processing - last_mille - oversized_fee
        margin = (profit / final_price * 100) if final_price > 0 else 0

        return {
            'price': final_price,
            'profit': profit,
            'margin': margin
        }

    def format_number(self, value):
        if value == 'N/A' or value is None:
            return 'N/A'
        try:
            num = float(value)
            if num == int(num):
                return f"{int(num):,}".replace(',', ' ')
            return f"{num:,.2f}".replace(',', ' ')
        except (ValueError, TypeError):
            return str(value)


def main():
    app = OzonCalculatorGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
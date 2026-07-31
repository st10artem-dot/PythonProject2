import requests
import json
import concurrent.futures
import re
import sys
import os


def resource_path(relative_path):
    """Получить путь к файлу, работает и в .exe и в .py"""
    try:
        # PyInstaller создает временную папку и хранит путь в _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)


class ReqAPI:
    def __init__(self):
        self.base_url = "https://api-seller.ozon.ru/"
        self.session = requests.Session()
        self.session.headers.update({'Content-Type': 'application/json'})

    def _requests(self, method, json_data=None, endpoint=None, client_id=None, api_key=None):
        headers = {
            'client-id': client_id,
            'api-key': api_key
        }
        url = self.base_url + endpoint

        if method == "GET":
            response = self.session.get(url, headers=headers)
            return response
        elif method == "POST":
            response = self.session.post(url, headers=headers, json=json_data)
            return response
        else:
            pass

    def req_post(self, endpoint, client_id=None, api_key=None, json_data=None):
        r = self._requests('POST', endpoint=endpoint, client_id=client_id, api_key=api_key, json_data=json_data)
        if r.status_code == 200:
            return r.json()
        else:
            print(f"код ошибки {r.status_code}")
            return {r.status_code}

    def req_get(self, endpoint, client_id=None, api_key=None, json_data=None):
        r = self._requests('GET', endpoint=endpoint, client_id=client_id, api_key=api_key, json_data=json_data)
        if r.status_code == 200:
            return r.json()
        else:
            print(f"код ошибки {r.status_code}")
            return {r.status_code}


class OzonAPI:
    def __init__(self):
        self.accounts = self._load_accounts()
        self.req_api = ReqAPI()

    def _load_accounts(self):
        config_path = resource_path('config/api_config.json')
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data.get('accounts', [])

    def find_sku_target(self, account, sku):
        if account:
            json_data = {
                "sku": [
                    str(sku)
                ]
            }
            r = self.req_api.req_post("/v3/product/info/list",
                                      account["client_id"],
                                      account["api_key"],
                                      json_data=json_data)
            return r

    def find_sku_all(self, sku):
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(self.accounts)) as executor:
            future_to_account = {
                executor.submit(self.find_sku_target, account, sku): account
                for account in self.accounts
            }

            for future in concurrent.futures.as_completed(future_to_account):
                account = future_to_account[future]
                print(f"Проверка аккаунта: {account['name']}")

                try:
                    r = future.result()

                    if r and r.get('items') and len(r.get('items', [])) > 0:
                        print(f"✓ SKU найден в аккаунте: {account['name']}")

                        for f in future_to_account:
                            f.cancel()
                        return {'response': r, 'account': account}

                except Exception as e:
                    print(f"Ошибка при проверке аккаунта {account['name']}: {e}")
                    continue

        print("SKU не найден ни в одном аккаунте")
        return None


class OzonClient:
    def __init__(self, account, sku, req_api):
        self.account = account
        self.sku = str(sku)
        self.req_api = req_api
        self.category = self.description_category_tree()

    def description_category_tree(self):
        json_data = {
            "language": "DEFAULT"
        }
        r = self.req_api.req_post("/v1/description-category/tree",
                                  self.account["client_id"],
                                  self.account["api_key"],
                                  json_data=json_data)
        return r

    def product_info_attributes(self):
        json_data = {
            "filter": {
                "sku": [self.sku],
                "visibility": "ALL"
            },
            "limit": 1000
        }
        r = self.req_api.req_post("/v4/product/info/attributes",
                                  self.account["client_id"],
                                  self.account["api_key"],
                                  json_data=json_data)
        return r

    def product_info_prices(self, offer_id):
        json_data = {
            "filter": {
                "offer_id": [offer_id],
                "visibility": "ALL"
            },
            "limit": 1000
        }
        r = self.req_api.req_post("/v5/product/info/prices",
                                  self.account["client_id"],
                                  self.account["api_key"],
                                  json_data=json_data)
        return r


class OzonCalculator:
    def __init__(self, prices, attributes, category_tree, all_comissions):
        self.prices = prices
        self.purchase_price = self.prices['items'][0]['price']['net_price']
        self.sale_price = self.prices['items'][0]['price']['marketing_seller_price']

        self.all_comissions = all_comissions

        self.attributes = attributes
        self.category_tree = category_tree

        # Получаем вес в кг (из атрибутов вес в граммах)
        weight_grams = self.attributes['result'][0].get('weight', 0)
        self.weight_kg = weight_grams / 1000 if weight_grams else 0

        # Негабарит - если вес >= 25 кг
        self.oversized_processing_fee = 300 if self.weight_kg >= 25 else 0

        self.comission_salle = self.comission_calc(self.all_comissions['comissions_price'])
        self.logistics_cost = self.logistics_calc(self.all_comissions['logistics_price'])
        self.aup_cost = self.aup_calc(self.all_comissions['aup_price'])

        self.equaring_cost = self.sale_price * 0.015

        self.shipment_processing_fbs = 10
        self.last_mille = 25
        self.logistic_markup_fbo = self.sale_price * 0.08
        self.nalog = self.sale_price * 0.06

    def find_category(self):
        """Находит название категории и типа товара из дерева по данным из attributes"""
        attr_category_id = self.attributes['result'][0]['description_category_id']
        attr_type_id = self.attributes['result'][0]['type_id']

        def search_in_tree(nodes):
            for node in nodes:
                if node.get('description_category_id') == attr_category_id:
                    for child in node.get('children', []):
                        if child.get('type_id') == attr_type_id:
                            return {
                                'category_name': node['category_name'],
                                'type_name': child['type_name']
                            }

                result = search_in_tree(node.get('children', []))
                if result:
                    return result
            return None

        result = search_in_tree(self.category_tree['result'])
        return result if result else {'error': 'Category or type not found'}

    def comission_calc(self, comissions_data):
        """Рассчитывает комиссию для FBO и FBS, возвращает словарь"""
        category_info = self.find_category()

        if 'error' in category_info:
            return category_info

        category_name = category_info['category_name']
        type_name = category_info['type_name']
        price = self.sale_price

        result = {}

        for logistics_type in ['FBO', 'FBS']:
            for item in comissions_data:
                if item['category'] == category_name and item['product_type'] == type_name:
                    rates = item['rates'].get(logistics_type, {})

                    for price_range, rate in rates.items():
                        if 'до' in price_range and 'свыше' not in price_range:
                            max_price = float(re.search(r'до\s*([\d\s]+)\s*руб', price_range).group(1).replace(' ', ''))
                            if price <= max_price:
                                result[logistics_type] = round(price * (rate * 100), 2)
                                break
                        elif 'свыше' in price_range:
                            numbers = re.findall(r'[\d\s]+', price_range)
                            min_price = float(numbers[0].replace(' ', ''))
                            max_price = float(numbers[1].replace(' ', '')) if len(numbers) > 1 else float('inf')
                            if min_price < price <= max_price:
                                result[logistics_type] = round(price * (rate * 100), 2)
                                break
                    else:
                        result[logistics_type] = None
                    break
            else:
                result[logistics_type] = None

        return result

    def logistics_calc(self, logistics_data):
        """Рассчитывает минимальную и максимальную стоимость логистики"""
        try:
            height = self.attributes['result'][0].get('height', 0)
            depth = self.attributes['result'][0].get('depth', 0)
            width = self.attributes['result'][0].get('width', 0)

            if height == 0 or depth == 0 or width == 0:
                return {'error': 'Missing dimensions', 'min': None, 'max': None}

            volume_liters = (height * depth * width) / 1_000_000
        except (KeyError, TypeError):
            return {'error': 'Invalid dimensions data', 'min': None, 'max': None}

        # Ищем подходящий диапазон
        for item in logistics_data:
            volume_range = item['Объем товара в литрах']

            # Парсим диапазон объёма
            if volume_range == "От 800,001 л":
                min_volume = 800.001
                if volume_liters >= min_volume:
                    return self._get_logistics_price_range(item, self.sale_price)
            else:
                parts = volume_range.replace(' л', '').split('-')
                min_volume = float(parts[0].replace(',', '.'))
                max_volume = float(parts[1].replace(',', '.'))

                if min_volume <= volume_liters <= max_volume:
                    return self._get_logistics_price_range(item, self.sale_price)

        return {'error': 'Logistics volume range not found', 'min': None, 'max': None}

    def _get_logistics_price_range(self, logistics_item, price):
        """Возвращает мин и макс стоимость логистики"""
        if price <= 300:
            return {
                'min': logistics_item.get('Минимум по полю Для товаров до 300 руб.', None),
                'max': logistics_item.get('Максимум по полю Для товаров до 300 руб.', None)
            }
        else:
            return {
                'min': logistics_item.get('Минимум по полю Для товаров свыше 300 руб', None),
                'max': logistics_item.get('Максимум по полю Для товаров свыше 300 руб.', None)
            }

    def aup_calc(self, aup_data):
        """Рассчитывает агентское вознаграждение (AUP) на основе цены продажи"""
        price = self.sale_price

        for price_range, rate in aup_data.items():
            if price_range == "до 20000":
                if price <= 20000:
                    return round(price * rate, 2)
            elif price_range == "от 100000":
                if price >= 100000:
                    return round(price * rate, 2)
            else:
                # Формат: "от 20000-30000"
                numbers = re.findall(r'[\d\s]+', price_range)
                if len(numbers) >= 2:
                    min_price = float(numbers[0].replace(' ', ''))
                    max_price = float(numbers[1].replace(' ', ''))
                    if min_price <= price <= max_price:
                        return round(price * rate, 2)

        return None

    def calculate_fbo_profit_margin(self):
        """Расчет прибыли и маржи для FBO"""
        commission = self.comission_salle.get('FBO', 0)
        logistics = self.logistics_cost
        logistics_value = logistics.get('min', 0) if isinstance(logistics, dict) else 0

        # Суммируем все расходы
        total_costs = (self.purchase_price + commission + logistics_value +
                       self.aup_cost + self.equaring_cost + self.nalog +
                       self.last_mille + self.logistic_markup_fbo + self.oversized_processing_fee)

        profit = self.sale_price - total_costs
        margin = (profit / self.sale_price * 100) if self.sale_price > 0 else 0

        return {'profit': profit, 'margin': margin}

    def calculate_fbs_profit_margin(self):
        """Расчет прибыли и маржи для FBS"""
        commission = self.comission_salle.get('FBS', 0)
        logistics = self.logistics_cost
        logistics_value = logistics.get('min', 0) if isinstance(logistics, dict) else 0

        # Суммируем все расходы
        total_costs = (self.purchase_price + commission + logistics_value +
                       self.aup_cost + self.equaring_cost + self.nalog +
                       self.shipment_processing_fbs + self.last_mille)

        profit = self.sale_price - total_costs
        margin = (profit / self.sale_price * 100) if self.sale_price > 0 else 0

        return {'profit': profit, 'margin': margin}

    def get_full_calculation(self):
        """Возвращает все расчёты в виде словаря"""

        # Получаем комиссии
        commission_fbo = self.comission_salle.get('FBO', 0) if isinstance(self.comission_salle, dict) else 0
        commission_fbs = self.comission_salle.get('FBS', 0) if isinstance(self.comission_salle, dict) else 0

        # Получаем логистику
        logistics_min = self.logistics_cost.get('min', 0) if isinstance(self.logistics_cost, dict) else 0
        logistics_max = self.logistics_cost.get('max', 0) if isinstance(self.logistics_cost, dict) else 0

        # Расчет прибыли FBO (с учетом негабарита)
        profit_fbo_min = (self.sale_price - self.purchase_price - commission_fbo - logistics_min -
                          self.aup_cost - self.equaring_cost - self.nalog - self.last_mille -
                          self.logistic_markup_fbo - self.oversized_processing_fee)
        profit_fbo_max = (self.sale_price - self.purchase_price - commission_fbo - logistics_max -
                          self.aup_cost - self.equaring_cost - self.nalog - self.last_mille -
                          self.logistic_markup_fbo - self.oversized_processing_fee)

        margin_fbo_min = (profit_fbo_min / self.sale_price * 100) if self.sale_price > 0 else 0
        margin_fbo_max = (profit_fbo_max / self.sale_price * 100) if self.sale_price > 0 else 0

        # Расчет прибыли FBS (с учетом негабарита)
        profit_fbs_min = (self.sale_price - self.purchase_price - commission_fbs - logistics_min -
                          self.aup_cost - self.equaring_cost - self.nalog - self.shipment_processing_fbs -
                          self.last_mille - self.oversized_processing_fee)
        profit_fbs_max = (self.sale_price - self.purchase_price - commission_fbs - logistics_max -
                          self.aup_cost - self.equaring_cost - self.nalog - self.shipment_processing_fbs -
                          self.last_mille - self.oversized_processing_fee)

        margin_fbs_min = (profit_fbs_min / self.sale_price * 100) if self.sale_price > 0 else 0
        margin_fbs_max = (profit_fbs_max / self.sale_price * 100) if self.sale_price > 0 else 0

        return {
            'purchase_price': self.purchase_price,
            'sale_price': self.sale_price,
            'commission': self.comission_salle,
            'logistics_cost': self.logistics_cost,
            'aup_cost': self.aup_cost,
            'equaring_cost': self.equaring_cost,
            'shipment_processing_fbs': self.shipment_processing_fbs,
            'last_mille': self.last_mille,
            'logistic_markup_fbo': self.logistic_markup_fbo,
            'nalog': self.nalog,
            'oversized_processing_fee': self.oversized_processing_fee,  # Добавляем
            'weight_kg': self.weight_kg,  # Добавляем вес для информации
            'FBO': {
                'profit_min': profit_fbo_min,
                'profit_max': profit_fbo_max,
                'margin_min': margin_fbo_min,
                'margin_max': margin_fbo_max,
                'profit': profit_fbo_min,  # для обратной совместимости
                'margin': margin_fbo_min  # для обратной совместимости
            },
            'FBS': {
                'profit_min': profit_fbs_min,
                'profit_max': profit_fbs_max,
                'margin_min': margin_fbs_min,
                'margin_max': margin_fbs_max,
                'profit': profit_fbs_min,  # для обратной совместимости
                'margin': margin_fbs_min  # для обратной совместимости
            }
        }

    def recalc_aup_for_price(self, new_price):
        """Пересчитывает АУП для новой цены"""
        aup_data = self.all_comissions.get('aup_price', {})
        for price_range, rate in aup_data.items():
            if price_range == "до 20000":
                if new_price <= 20000:
                    return round(new_price * rate, 2)
            elif price_range == "от 100000":
                if new_price >= 100000:
                    return round(new_price * rate, 2)
            else:
                import re
                numbers = re.findall(r'[\d\s]+', price_range)
                if len(numbers) >= 2:
                    min_price = float(numbers[0].replace(' ', ''))
                    max_price = float(numbers[1].replace(' ', ''))
                    if min_price <= new_price <= max_price:
                        return round(new_price * rate, 2)
        return round(new_price * 0.06, 2)


def init_json():
    logistics_path = resource_path('config/logistics.json')
    comissions_path = resource_path('config/comissions.json')
    aup_path = resource_path('config/aup.json')

    with open(logistics_path, 'r', encoding='utf-8') as f:
        logistics_price = json.load(f)
    with open(comissions_path, 'r', encoding='utf-8') as f:
        comissions_price = json.load(f)
    with open(aup_path, 'r', encoding='utf-8') as f:
        aup_price = json.load(f)
    return {"logistics_price": logistics_price, "comissions_price": comissions_price, "aup_price": aup_price}


def main(find_sku=2862652090):
    all_comissions = init_json()
    oapi = OzonAPI()

    targ_sku = oapi.find_sku_all(find_sku)

    if targ_sku is None:
        print('конец')
        return

    pr_inf = targ_sku['response']
    account = targ_sku['account']

    oz_client = OzonClient(account, find_sku, oapi.req_api)

    category_tree = oz_client.category

    attributes = oz_client.product_info_attributes()

    offer_id = attributes['result'][0]['offer_id']

    prices = oz_client.product_info_prices(offer_id)

    calculation = OzonCalculator(prices, attributes, category_tree, all_comissions)
    result_calculation = calculation.get_full_calculation()

    print(f"Закуп: {result_calculation['purchase_price']}")
    print(f"Продажа: {result_calculation['sale_price']}")
    print(f"Комиссии FBO/FBS: {result_calculation['commission']}")
    print(f"Логистика: {result_calculation['logistics_cost']}")
    print(f"АУП: {result_calculation['aup_cost']}")
    print(f"Эквайринг: {result_calculation['equaring_cost']}")
    print(f"Обработка FBS: {result_calculation['shipment_processing_fbs']}")
    print(f"Последняя миля: {result_calculation['last_mille']}")
    print(f"Наценка к логистике FBO 8%: {result_calculation['logistic_markup_fbo']}")
    print(f"Налог 6%: {result_calculation['nalog']}")


if __name__ == '__main__':
    main()
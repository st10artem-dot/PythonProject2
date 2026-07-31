import json

# Читаем существующий файл
with open('comission_full.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

# Создаем оптимизированную структуру
optimized_data = {}

for item in data:
    from_cluster = item["Кластер отправки"]
    to_cluster = item["Кластер назначения"]
    volume = item["Объём товара"]

    # Создаем вложенную структуру
    if from_cluster not in optimized_data:
        optimized_data[from_cluster] = {}

    if to_cluster not in optimized_data[from_cluster]:
        optimized_data[from_cluster][to_cluster] = {}

    # Добавляем данные по объему
    optimized_data[from_cluster][to_cluster][volume] = {
        "до_300": item["Для товаров до 300 руб."],
        "свыше_300": item["Для товаров свыше 300 руб."]
    }

# Сохраняем оптимизированный JSON
with open('comission_full_optimized.json', 'w', encoding='utf-8') as f:
    json.dump(optimized_data, f, ensure_ascii=False, indent=2)

print("Файл успешно перепакован в comission_full_optimized.json")
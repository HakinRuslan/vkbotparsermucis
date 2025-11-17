import requests, time, csv, re
from bs4 import BeautifulSoup
from rapidfuzz import fuzz, utils
from config import TOKEN

SONG_QUERY = "Lida - Фото со звездой"

def fetch_users(offset):
    params = {
        "access_token": TOKEN,
        "v": "5.131",
        "country": 1,
        "count": 100,
        "offset": offset,
        "fields": "id,first_name,last_name,domain,sex,city"
    }
    resp = requests.get("https://api.vk.com/method/users.search", params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"VK API error: {data['error']}")
    return data["response"]

def main():
    offset = 0
    total_fetched = 0
    all_users = []

    while total_fetched < 1000:
        try:
            resp = fetch_users(offset)
        except RuntimeError as e:
            print("API error:", e)
            break
        except requests.RequestException as e:
            print("Network error:", e)
            time.sleep(5)
            continue

        items = resp.get("items", [])
        if not items:
            print("Больше нет результатов.")
            break

        all_users.extend(items)
        fetched = len(items)
        total_fetched += fetched
        print(f"Получено {fetched} пользователей, всего {total_fetched}")

        if fetched < COUNT:
            break

        offset += fetched

        time.sleep(0.34)  # приблизительно 3 запроса в секунду
        def norm(s):
            s = s.lower()
            s = re.sub(r'[\W_]+', ' ', s)
            s = re.sub(r'\s+', ' ', s).strip()
            return s

    q = norm(SONG_QUERY)

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as fout:
        writer = csv.writer(fout)
        writer.writerow(["user","url","match_text","score"])
        for uid in all_users:
            url = f"https://m.vk.com/{uid['id']}"  # мобильная версия проще для парсинга
            try:
                r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"}, timeout=10)
                if r.status_code != 200:
                    time.sleep(1)
                    continue
                soup = BeautifulSoup(r.text, "html.parser")
                # Соберём все тексты, где может быть трек: posts, audios, about
                texts = []
                # описание профиля
                about = soup.select_one(".mv_profile_info, .pv_info")
                if about:
                    texts.append(about.get_text(" ", strip=True))
                # посты
                for el in soup.select(".page_post, .post, .pv_post"):
                    texts.append(el.get_text(" ", strip=True))
                # блоки аудио (зависит от шаблона)
                for a in soup.find_all("a"):
                    texts.append(a.get_text(" ", strip=True))
                combined = " | ".join(t for t in texts if t)
                if not combined:
                    time.sleep(0.5)
                    continue
                combined_norm = norm(combined)
                # простая стратегия: проверяем вхождение или fuzzy
                score = 0
                if q in combined_norm:
                    score = 100
                    match_text = SONG_QUERY
                else:
                    score = fuzz.partial_ratio(q, combined_norm)
                    match_text = combined[:200]
                if score >= 85:
                    writer.writerow([uid, url, match_text, score])
                time.sleep(0.5)  # пауза между запросами
            except Exception as e:
                time.sleep(1)
                continue
    # Пример обработки результатов
    for u in all_users:
        uid = u.get("id")
        name = f"{u.get('first_name','')} {u.get('last_name','')}"
        domain = u.get("domain")
        city = u.get("city", {}).get("title") if u.get("city") else None
        print(uid, name, domain, city)

if __name__ == "__main__":
    main()
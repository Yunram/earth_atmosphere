import os
import re
import time

import pytest
from selenium.webdriver import Chrome, ChromeOptions
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.expected_conditions import presence_of_element_located
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager


WIKIPEDIA_URL = "https://ru.wikipedia.org/"
EARTH_QUERY = "Земля"
EXPECTED_OXYGEN_PERCENT = "20,95"
EXPECTED_KEYWORD = "кислород"
UNREALISTIC_OXYGEN_PERCENT = "50"


@pytest.fixture(scope="module")
def driver() -> Chrome:
    options = ChromeOptions()
    
    # По умолчанию запускаем с видимым браузером
    # Для headless режима установите переменную окружения HEADLESS=true
    if os.getenv("HEADLESS", "false").lower() == "true":
        options.add_argument("--headless=new")
    
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    # Увеличиваем размер окна для лучшей видимости
    options.add_argument("--start-maximized")

    chrome = Chrome(service=Service(ChromeDriverManager().install()), options=options)
    chrome.set_window_size(1400, 900)

    yield chrome

    chrome.quit()


def _open_earth_article(drv: Chrome) -> None:
    drv.get(WIKIPEDIA_URL)

    search_input = WebDriverWait(drv, 10).until(
        presence_of_element_located((By.ID, "searchInput"))
    )
    search_input.clear()
    search_input.send_keys(EARTH_QUERY)
    search_input.send_keys(Keys.ENTER)

    # Ждем загрузки страницы (либо статьи, либо результатов поиска)
    time.sleep(2)  # Даем время на загрузку
    
    # Проверяем, что мы на странице результатов поиска
    current_url = drv.current_url.lower()
    if "search" in current_url or "поиск" in current_url:
        # Ищем первую ссылку в результатах поиска
        # Пробуем разные селекторы для результатов поиска
        selectors = [
            ".mw-search-results .mw-search-result-heading a",
            ".searchresults .mw-search-result-heading a", 
            ".mw-search-results a",
            ".searchresults a",
            "ul.mw-search-results li a",
            ".mw-search-result a"
        ]
        
        first_result_link = None
        for selector in selectors:
            try:
                elements = drv.find_elements(By.CSS_SELECTOR, selector)
                if elements:
                    first_result_link = elements[0]
                    break
            except:
                continue
        
        if first_result_link:
            first_result_link.click()
            time.sleep(2)  # Ждем перехода
    
    # Ждем загрузки статьи - проверяем наличие заголовка
    WebDriverWait(drv, 10).until(
        presence_of_element_located((By.ID, "firstHeading"))
    )
    
    # Дополнительная проверка, что мы на правильной странице
    heading_text = drv.find_element(By.ID, "firstHeading").text.lower()
    assert "земля" in heading_text or "earth" in heading_text, (
        f"Не удалось открыть статью о Земле. Заголовок: {drv.find_element(By.ID, 'firstHeading').text}"
    )


def test_oxygen_content_is_accurate(driver: Chrome) -> None:
    _open_earth_article(driver)

    # Ждем загрузки основного контента
    WebDriverWait(driver, 10).until(
        presence_of_element_located((By.ID, "mw-content-text"))
    )

    # Получаем весь текст страницы
    page_text = driver.find_element(By.TAG_NAME, "body").text
    page_text_lower = page_text.lower()

    # Проверяем, что на странице есть упоминание кислорода
    assert EXPECTED_KEYWORD in page_text_lower, (
        "В статье не найдено упоминание кислорода."
    )

    # Ищем все числа с десятичной частью рядом с процентами
    # Паттерн ищет: число с запятой/точкой, затем пробелы и знак %
    percentage_pattern = re.compile(r"(\d+[,\.]\d+)\s*%")
    all_percentages = percentage_pattern.findall(page_text)
    
    # Нормализуем найденные проценты (заменяем точку на запятую)
    normalized_percentages = [p.replace(".", ",") for p in all_percentages]
    
    # Ищем упоминания кислорода в тексте и проверяем контекст вокруг них
    # Разбиваем текст на предложения/фразы для поиска контекста
    oxygen_context_pattern = re.compile(
        r".{0,150}кислород.{0,150}",
        re.IGNORECASE | re.DOTALL
    )
    oxygen_contexts = oxygen_context_pattern.findall(page_text)
    
    # Ищем процентные значения в контексте кислорода
    found_oxygen_percentages = []
    for context in oxygen_contexts:
        context_percentages = percentage_pattern.findall(context)
        found_oxygen_percentages.extend([p.replace(".", ",") for p in context_percentages])
    
    # Проверяем, что найдено ожидаемое значение
    # Проверяем как в общем списке, так и в контексте кислорода
    all_found = list(set(normalized_percentages + found_oxygen_percentages))
    
    assert EXPECTED_OXYGEN_PERCENT in all_found, (
        f"В статье не найдено ожидаемое значение содержания кислорода "
        f"{EXPECTED_OXYGEN_PERCENT} %. "
        f"Найдены проценты в контексте кислорода: {list(set(found_oxygen_percentages))}"
    )


def test_unrealistic_oxygen_value_is_absent(driver: Chrome) -> None:
    _open_earth_article(driver)

    elements_with_unrealistic_value = driver.find_elements(
        By.XPATH,
        f"//*[contains(normalize-space(.), '{UNREALISTIC_OXYGEN_PERCENT} %') "
        f"and contains(translate(., 'КИСЛОРОД', 'кислород'), '{EXPECTED_KEYWORD}')]",
    )

    assert not elements_with_unrealistic_value, (
        "На странице найдена информация о нереалистичном значении содержания "
        f"кислорода — {UNREALISTIC_OXYGEN_PERCENT} %."
    )


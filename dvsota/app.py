import logging
import sys
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException, NoSuchElementException, StaleElementReferenceException

LOG_FILE = "dvsota_monitor.log"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger("DvsotaMonitor")


def create_driver():
    logger.info("Инициализация Safari")
    try:
        driver = webdriver.Safari()
        driver.set_page_load_timeout(40)
        logger.info("Safari успешно запущен")
        return driver
    except WebDriverException as e:
        logger.critical(f"Ошибка запуска Safari: {e}")
        raise


def check_product(driver, url):
    logger.info(f"Открываем страницу: {url}")

    try:
        driver.get(url)

        wait = WebDriverWait(driver, 30)

        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        logger.info("Страница загружена")

        time.sleep(4)

        candidates = driver.find_elements(By.CSS_SELECTOR, "span[class*='to-cart'], .button_block span.btn-lg")

        for elem in candidates:
            try:
                text = elem.text.strip()
                html = elem.get_attribute("innerHTML") or ""
                classes = elem.get_attribute("class") or ""

                if not elem.is_displayed():
                    continue

                has_text = any(
                    phrase in text.lower() or phrase in html.lower()
                    for phrase in ["в корзину", "в корзину", "купить", "добавить в корзину"]
                )

                if has_text:
                    if "in-cart" in classes.lower():
                        logger.info("Найдена кнопка/ссылка 'В корзине' → товар доступен")
                        return True

                    if elem.is_enabled():
                        logger.info("Найдена активная кнопка с текстом 'В корзину' → товар в наличии")
                        logger.debug(f"Элемент: {elem.get_attribute('outerHTML')[:300]}...")
                        return True
                    else:
                        logger.info("Кнопка 'В корзину' найдена, но отключена")
                        return False

            except (StaleElementReferenceException, Exception):
                continue

        selectors = [
            "span.to-cart.btn-lg",
            "span.btn-lg.to-cart",
            ".button_block span.to-cart",
            "span[data-item].to-cart",
            ".button_block span.btn-default.transition_bg"
        ]

        for selector in selectors:
            try:
                btn = wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, selector))
                )
                text = (btn.text or "").lower()
                if "в корзину" in text or "в корзину" in (btn.get_attribute("innerHTML") or "").lower():
                    logger.info(f"Кнопка найдена по селектору {selector} и кликабельна → товар доступен")
                    return True
            except TimeoutException:
                continue

        try:
            in_cart = driver.find_element(By.CSS_SELECTOR, "a.in-cart.btn-lg:not([style*='display:none'])")
            if in_cart.is_displayed():
                logger.info("Найдена видимая ссылка 'В корзине' → товар доступен / уже в корзине")
                return True
        except NoSuchElementException:
            pass

        absent_indicators = [
            "//*[contains(translate(text(), 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ', 'абвгдеёжзийклмнопрстуфхцчшщъыьэюя'), 'нет в наличии')]",
            "//*[contains(translate(text(), 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ', 'абвгдеёжзийклмнопрстуфхцчшщъыьэюя'), 'предзаказ')]",
            "//*[contains(@class, 'out-of-stock') or contains(@class, 'not-available') or contains(text(), 'Нет') and contains(text(), 'наличии')]"
        ]

        for xp in absent_indicators:
            try:
                el = driver.find_element(By.XPATH, xp)
                if el.is_displayed():
                    logger.warning(f"Обнаружен признак отсутствия: {el.text.strip()[:120]}...")
                    return False
            except:
                continue

        logger.warning("Кнопка 'В корзину' / 'В корзине' не обнаружена → считаем товар недоступным")
        return False

    except Exception as e:
        logger.exception(f"Ошибка при проверке страницы: {e}")
        return False


if __name__ == "__main__":
    product_url = "https://dvsota.ru/catalog/smartfony/smartfon_apple_iphone_16_128gb_black/"

    logger.info("=== Запуск мониторинга DVSOTA ===")

    driver = None
    try:
        driver = create_driver()
        available = check_product(driver, product_url)

        if available:
            logger.info("РЕЗУЛЬТАТ: ТОВАР ДОСТУПЕН")
        else:
            logger.info("РЕЗУЛЬТАТ: товар недоступен")

    finally:
        if driver is not None:
            logger.info("Закрытие Safari...")
            try:
                driver.quit()
                logger.info("Safari закрыт")
            except Exception as e:
                logger.warning(f"Ошибка закрытия браузера: {e}")

    logger.info("=== Завершение работы ===")
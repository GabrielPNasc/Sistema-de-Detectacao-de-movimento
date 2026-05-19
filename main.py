import cv2
import numpy as np
import time
import ctypes
import winsound
import pyperclip
import win32gui
import win32ui
import win32con
import win32clipboard

from io import BytesIO
from PIL import Image

from datetime import datetime

from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

# =====================================================
# CONFIG
# =====================================================

NUMERO = "..."

PROFILE_PATH = r"C:\chrome-bot-profile"

# NOME DA JANELA DA CAMERA
NOME_JANELA = "Intelbras SIMPlay"

MIN_AREA = 2000

COOLDOWN = 30

# =====================================================
# CLIPBOARD
# =====================================================

def send_to_clipboard(image_bytes):

    image = Image.open(BytesIO(image_bytes))

    output = BytesIO()

    image.convert("RGB").save(output, "BMP")

    data = output.getvalue()[14:]

    win32clipboard.OpenClipboard()

    win32clipboard.EmptyClipboard()

    win32clipboard.SetClipboardData(
        win32clipboard.CF_DIB,
        data
    )

    win32clipboard.CloseClipboard()

# =====================================================
# ENCONTRAR JANELA
# =====================================================

def encontrar_janela(parte_nome):

    resultado = []

    def callback(hwnd, extra):

        if win32gui.IsWindowVisible(hwnd):

            titulo = win32gui.GetWindowText(hwnd)

            if parte_nome.lower() in titulo.lower():

                resultado.append(hwnd)

    win32gui.EnumWindows(
        callback,
        None
    )

    if resultado:

        return resultado[0]

    return None

# =====================================================
# CAPTURA OFFSCREEN
# =====================================================

def capturar_janela(nome):

    hwnd = encontrar_janela(nome)

    if hwnd is None:

        return None

    left, top, right, bottom = win32gui.GetWindowRect(hwnd)

    width = right - left
    height = bottom - top

    hwndDC = win32gui.GetWindowDC(hwnd)

    mfcDC = win32ui.CreateDCFromHandle(hwndDC)

    saveDC = mfcDC.CreateCompatibleDC()

    saveBitMap = win32ui.CreateBitmap()

    saveBitMap.CreateCompatibleBitmap(
        mfcDC,
        width,
        height
    )

    saveDC.SelectObject(saveBitMap)

    result = ctypes.windll.user32.PrintWindow(
        hwnd,
        saveDC.GetSafeHdc(),
        3
    )

    bmpinfo = saveBitMap.GetInfo()

    bmpstr = saveBitMap.GetBitmapBits(True)

    img = np.frombuffer(
        bmpstr,
        dtype=np.uint8
    )

    img.shape = (
        bmpinfo['bmHeight'],
        bmpinfo['bmWidth'],
        4
    )

    win32gui.DeleteObject(
        saveBitMap.GetHandle()
    )

    saveDC.DeleteDC()

    mfcDC.DeleteDC()

    win32gui.ReleaseDC(
        hwnd,
        hwndDC
    )

    if result != 1:

        return None

    frame = cv2.cvtColor(
        img,
        cv2.COLOR_BGRA2BGR
    )

    return frame

# =====================================================
# CHROME
# =====================================================

options = Options()

options.add_argument(
    f"--user-data-dir={PROFILE_PATH}"
)

driver = webdriver.Chrome(
    service=Service(
        ChromeDriverManager().install()
    ),
    options=options
)

# =====================================================
# WHATSAPP
# =====================================================

driver.get(
    f"https://web.whatsapp.com/send?phone={NUMERO}"
)

print("AGUARDANDO WHATSAPP...")

WebDriverWait(driver, 60).until(
    EC.presence_of_element_located((
        By.XPATH,
        '//footer//div[@contenteditable="true"]'
    ))
)

print("WHATSAPP PRONTO")

# =====================================================
# LOOP
# =====================================================

frame_anterior = None

ultimo_alerta = 0

while True:

    frame = capturar_janela(
        NOME_JANELA
    )

    if frame is None:

        print("JANELA NAO ENCONTRADA")

        time.sleep(1)

        continue

    gray = cv2.cvtColor(
        frame,
        cv2.COLOR_BGR2GRAY
    )

    gray = cv2.GaussianBlur(
        gray,
        (21, 21),
        0
    )

    # =================================================
    # PRIMEIRO FRAME
    # =================================================

    if frame_anterior is None:

        frame_anterior = gray

        continue

    # =================================================
    # TAMANHO DIFERENTE
    # =================================================

    if frame_anterior.shape != gray.shape:

        frame_anterior = gray

        continue

    # =================================================
    # DIFERENCA
    # =================================================

    diferenca = cv2.absdiff(
        frame_anterior,
        gray
    )

    thresh = cv2.threshold(
        diferenca,
        25,
        255,
        cv2.THRESH_BINARY
    )[1]

    thresh = cv2.dilate(
        thresh,
        None,
        iterations=2
    )

    contornos, _ = cv2.findContours(
        thresh,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE
    )

    movimento = False

    for contorno in contornos:

        area = cv2.contourArea(contorno)

        if area < MIN_AREA:
            continue

        movimento = True

    # =================================================
    # ALERTA
    # =================================================

    if movimento:

        agora = time.time()

        if agora - ultimo_alerta > COOLDOWN:

            ultimo_alerta = agora

            print("MOVIMENTO DETECTADO")

            winsound.Beep(
                2500,
                1500
            )

            # =========================================
            # PRINT
            # =========================================

            nome_print = "alerta.png"

            cv2.imwrite(
                nome_print,
                frame
            )

            with open(nome_print, "rb") as f:

                send_to_clipboard(
                    f.read()
                )

            # =========================================
            # CHAT
            # =========================================

            chat = WebDriverWait(
                driver,
                20
            ).until(
                EC.presence_of_element_located((
                    By.XPATH,
                    '//footer//div[@contenteditable="true"]'
                ))
            )

            chat.click()

            # =========================================
            # COLAR IMAGEM
            # =========================================

            ActionChains(driver)\
                .key_down(Keys.CONTROL)\
                .send_keys("v")\
                .key_up(Keys.CONTROL)\
                .perform()

            print("COLANDO IMAGEM")

            time.sleep(5)

            # =========================================
            # LEGENDA
            # =========================================

            legenda = WebDriverWait(
                driver,
                15
            ).until(
                EC.presence_of_element_located((
                    By.XPATH,
                    '//div[@contenteditable="true" and @data-tab]'
                ))
            )

            legenda.click()

            horario = datetime.now().strftime(
                "%H:%M:%S"
            )

            mensagem = (
                f"⚠ Movimento detectado às {horario}"
            )

            pyperclip.copy(
                mensagem
            )

            # =========================================
            # COLAR TEXTO
            # =========================================

            ActionChains(driver)\
                .key_down(Keys.CONTROL)\
                .send_keys("v")\
                .key_up(Keys.CONTROL)\
                .perform()

            time.sleep(2)

            # =========================================
            # ENVIAR
            # =========================================

            legenda.send_keys(
                Keys.ENTER
            )

            print("ALERTA ENVIADO")

            time.sleep(3)

    # =================================================
    # UPDATE FRAME
    # =================================================

    frame_anterior = gray

    # =================================================
    # MONITORAMENTO
    # =================================================

    cv2.imshow(
        "Monitoramento",
        frame
    )

    # =================================================
    # ESC
    # =================================================

    if cv2.waitKey(1) == 27:
        break

cv2.destroyAllWindows()
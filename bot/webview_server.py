"""
Веб-сервер для WebView интерфейса Telegram бота.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from core.cart import cart_manager
from core.orders import order_manager
from core.database import init_database
import logging
import json

app = Flask(__name__)
CORS(app)  # Разрешаем CORS для Telegram WebView

# cart_manager импортирован из cart.py как глобальный экземпляр
logger = logging.getLogger(__name__)


@app.route('/')
def index():
    """Главная страница для проверки работы сервера"""
    from datetime import datetime
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>WebView Server Status</title>
        <style>
            body { font-family: Arial, sans-serif; text-align: center; padding: 50px; }
            .success { color: green; font-size: 24px; }
        </style>
    </head>
    <body>
        <h1 class="success">✅ WebView сервер работает!</h1>
        <p>Порт: 5005</p>
        <p>Время: """ + str(__import__('datetime').datetime.now()) + """</p>
    </body>
    </html>
    """, 200

@app.route('/webview')
def webview():
    """Главная страница каталога запчастей"""
    user_id = request.args.get('user_id', type=int)
    session_id = request.args.get('session_id')
    
    # Получаем результаты поиска - если user_id есть, используем его
    # Если нет - JavaScript получит user_id из Telegram WebApp API и загрузит результаты
    results = None
    if user_id:
        results = cart_manager.get_search_results(user_id)
        # Не возвращаем 404 здесь - пусть JavaScript попробует загрузить через API
        # Это нужно на случай, если user_id из URL отличается от user_id в Telegram WebApp API
    
    # Рендерим HTML - user_id может быть None, обработаем на клиенте
    html = WEBVIEW_HTML.replace('{{ user_id }}', str(user_id) if user_id else 'null').replace('{{ results | tojson }}', json.dumps(results) if results else 'null')
    return html


@app.route('/cart')
def cart():
    """Страница корзины"""
    user_id = request.args.get('user_id', type=int)
    
    # Если user_id не передан в URL, будем получать его на клиенте через Telegram WebApp API
    # Рендерим HTML - user_id может быть None, обработаем на клиенте
    cart_data = None
    if user_id:
        cart_data = cart_manager.get_cart(user_id)
    
    html = CART_HTML.replace('{{ user_id }}', str(user_id) if user_id else 'null').replace('{{ cart | tojson }}', json.dumps(cart_data or {'items': []}))
    return html


@app.route('/api/add_to_cart', methods=['POST'])
def add_to_cart():
    """API для добавления товара в корзину"""
    data = request.json
    user_id = data.get('user_id')
    offer = data.get('offer')
    quantity = data.get('quantity', 1)
    
    if not user_id or not offer:
        return jsonify({'success': False, 'error': 'Недостаточно данных'}), 400
    
    cart_manager.add_to_cart(user_id, offer, quantity)
    return jsonify({'success': True})


@app.route('/api/update_quantity', methods=['POST'])
def update_quantity():
    """API для обновления количества товара"""
    data = request.json
    user_id = data.get('user_id')
    offer_id = data.get('offer_id')
    quantity = data.get('quantity')
    
    if not user_id or not offer_id or quantity is None:
        return jsonify({'success': False, 'error': 'Недостаточно данных'}), 400
    
    cart_manager.update_quantity(user_id, offer_id, quantity)
    return jsonify({'success': True})


@app.route('/api/remove_from_cart', methods=['POST'])
def remove_from_cart():
    """API для удаления товара из корзины"""
    data = request.json
    user_id = data.get('user_id')
    offer_id = data.get('offer_id')
    
    if not user_id or not offer_id:
        return jsonify({'success': False, 'error': 'Недостаточно данных'}), 400
    
    cart_manager.remove_from_cart(user_id, offer_id)
    return jsonify({'success': True})


@app.route('/api/get_cart', methods=['GET'])
def get_cart():
    """API для получения корзины"""
    user_id = request.args.get('user_id', type=int)
    
    if not user_id:
        return jsonify({'success': False, 'error': 'Не указан user_id'}), 400
    
    cart = cart_manager.get_cart(user_id)
    return jsonify({'success': True, 'cart': cart})


@app.route('/api/create_order', methods=['POST'])
def create_order():
    """API для создания заказа"""
    data = request.get_json()
    user_id = data.get('user_id')
    
    if not user_id:
        return jsonify({'success': False, 'error': 'Не указан user_id'}), 400
    
    # Получаем корзину
    cart = cart_manager.get_cart(user_id)
    if not cart or not cart.get('items'):
        return jsonify({'success': False, 'error': 'Корзина пуста'}), 400
    
    # Создаем заказ
    # order_manager уже импортирован в начале файла
    order = order_manager.create_order(
        user_id=user_id,
        items=cart['items'],
        total_price=cart['total_price']
    )
    
    if not order:
        return jsonify({'success': False, 'error': 'Ошибка при создании заказа'}), 500
    
    # Очищаем корзину
    cart_manager.clear_cart(user_id)
    
    # Отправляем заказ менеджерам через бота
    # Используем отдельный механизм, чтобы избежать циклических импортов
    try:
        # Сохраняем информацию о заказе для отправки менеджерам
        # Бот будет проверять новые заказы и отправлять их менеджерам
        print(f"📦 Создан заказ {order['order_number']} для user_id {user_id}")
        print(f"   Сумма: {order['total_price']:.2f} ₽")
        print(f"   Товаров: {len(order['items'])}")
        
        # Отправляем сообщение клиенту о создании заказа
        try:
            from bot.bot import bot
            from core.message_manager import message_manager
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
            
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu")]
            ])
            
            message_text = f"✅ Заказ оформлен!\n\n"
            message_text += f"📋 Номер заказа: {order['order_number']}\n"
            message_text += f"💰 Сумма: {order['total_price']:.2f} ₽\n"
            message_text += f"📦 Товаров: {len(order['items'])}\n\n"
            message_text += f"Ожидайте подтверждения от менеджера."
            
            # Используем правильный способ запуска асинхронного кода из Flask
            # Используем asyncio.run() в отдельном потоке для правильной работы с таймаутами
            import asyncio
            import threading
            
            async def send_message_coro():
                """Корутина для отправки сообщения"""
                try:
                    sent_message = await bot.send_message(user_id, message_text, reply_markup=keyboard)
                    message_manager.add_message(user_id, sent_message.message_id)
                except Exception as e:
                    print(f"⚠️ Ошибка при отправке сообщения: {e}")
            
            def send_message_async():
                """Функция для запуска в отдельном потоке"""
                try:
                    # Создаем новый event loop для этого потока
                    # Используем asyncio.run() для правильной работы с таймаутами
                    asyncio.run(send_message_coro())
                except Exception as e:
                    print(f"⚠️ Ошибка в async потоке: {e}")
            
            # Запускаем в отдельном потоке
            thread = threading.Thread(target=send_message_async, daemon=True)
            thread.start()
        except Exception as e:
            print(f"⚠️ Ошибка при отправке сообщения клиенту: {e}")
    except Exception as e:
        print(f"⚠️ Ошибка при обработке заказа: {e}")
    
    return jsonify({
        'success': True,
        'order': {
            'order_number': order['order_number'],
            'total_price': order['total_price']
        }
    })


@app.route('/api/get_search_results', methods=['GET'])
def get_search_results():
    """API для получения результатов поиска"""
    user_id = request.args.get('user_id', type=int)
    
    if not user_id:
        return jsonify({'success': False, 'error': 'Не указан user_id'}), 400
    
    # Логируем для отладки
    print(f"🔍 Запрос результатов для user_id: {user_id}")
    
    results = cart_manager.get_search_results(user_id)
    if not results:
        # Проверяем, какие user_id есть в сохраненных результатах
        print(f"⚠️  Результаты не найдены для user_id: {user_id}")
        print(f"📋 Доступные user_id в кэше: {list(cart_manager._search_results.keys()) if hasattr(cart_manager, '_search_results') else 'N/A'}")
        return jsonify({'success': False, 'error': 'Результаты поиска не найдены'}), 404
    
    print(f"✅ Результаты найдены для user_id: {user_id}")
    return jsonify({'success': True, 'results': results})


# HTML шаблоны
WEBVIEW_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Каталог запчастей</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f5f5;
            padding: 10px;
        }
        .container { max-width: 100%; }
        .section {
            background: white;
            border-radius: 12px;
            padding: 15px;
            margin-bottom: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .section-title {
            font-size: 18px;
            font-weight: 600;
            margin-bottom: 15px;
            color: #333;
        }
        .brand-group {
            margin-bottom: 20px;
        }
        .brand-name {
            font-size: 16px;
            font-weight: 600;
            color: #1976d2;
            margin-bottom: 10px;
            padding-bottom: 5px;
            border-bottom: 2px solid #e0e0e0;
        }
        .offer-card {
            background: #fafafa;
            border: 1px solid #e0e0e0;
            border-radius: 8px;
            padding: 12px;
            margin-bottom: 10px;
        }
        .offer-header {
            display: flex;
            justify-content: space-between;
            align-items: start;
            margin-bottom: 8px;
        }
        .offer-name {
            font-weight: 500;
            color: #333;
            flex: 1;
        }
        .offer-price {
            font-size: 18px;
            font-weight: 600;
            color: #1976d2;
        }
        .offer-info {
            font-size: 12px;
            color: #666;
            margin-bottom: 8px;
        }
        .offer-actions {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        .quantity-control {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .quantity-btn {
            width: 32px;
            height: 32px;
            border: 1px solid #ddd;
            background: white;
            border-radius: 4px;
            cursor: pointer;
            font-size: 18px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
        }
        .quantity-btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            background: #f5f5f5;
        }
        .quantity-btn:hover:not(:disabled) {
            background: #e0e0e0;
        }
        .quantity-input {
            width: 50px;
            height: 32px;
            text-align: center;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .add-btn {
            background: #1976d2;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 14px;
        }
        .add-btn:hover { background: #1565c0; }
        .badge {
            display: inline-block;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 500;
            margin-left: 8px;
        }
        .badge-original { background: #4caf50; color: white; }
        .badge-in-stock { background: #4caf50; color: white; }
        .badge-awaiting { background: #ff9800; color: white; }
    </style>
</head>
<body>
    <div class="container">
        <h1 style="margin-bottom: 20px; color: #333;">🔍 Каталог запчастей</h1>
        
        <div id="requested-section" class="section">
            <div class="section-title">📌 Запрошенный артикул</div>
            <div id="requested-content"></div>
        </div>
        
        <div id="in-stock-section" class="section">
            <div class="section-title">✅ В наличии</div>
            <div id="in-stock-content"></div>
        </div>
        
        <div id="awaiting-section" class="section">
            <div class="section-title">⏳ Под заказ</div>
            <div id="awaiting-content"></div>
        </div>
    </div>

    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <script>
        // Получаем user_id из URL или из Telegram WebApp API
        let userId = {{ user_id }};
        let results = {{ results | tojson }};
        
        // Если user_id не передан в URL, получаем из Telegram WebApp API
        if (!userId && window.Telegram && window.Telegram.WebApp) {
            const tg = window.Telegram.WebApp;
            tg.ready();
            
            // Пытаемся получить user_id из initData
            if (tg.initDataUnsafe && tg.initDataUnsafe.user) {
                userId = tg.initDataUnsafe.user.id;
            } else if (tg.initData) {
                // Парсим initData если нужно
                try {
                    const params = new URLSearchParams(tg.initData);
                    const userParam = params.get('user');
                    if (userParam) {
                        const user = JSON.parse(decodeURIComponent(userParam));
                        userId = user.id;
                    }
                } catch (e) {
                    console.error('Error parsing initData:', e);
                }
            }
        }
        
        // Функция для загрузки результатов
        function loadResults() {
            if (!userId) {
                document.body.innerHTML = `
                    <div style="padding: 20px; text-align: center;">
                        <h2 style="color: #f44336;">❌ Ошибка</h2>
                        <p>Не удалось определить пользователя.</p>
                        <p style="color: #666; font-size: 14px; margin-top: 20px;">
                            Пожалуйста, закройте WebView и попробуйте снова.
                        </p>
                    </div>
                `;
                return;
            }
            
            // Если результаты уже есть, используем их
            if (results && results.requested_article !== undefined) {
                renderAll();
                return;
            }
            
            // Иначе загружаем с сервера
            console.log('🔍 Загрузка результатов для user_id:', userId);
            fetch(`/api/get_search_results?user_id=${userId}`)
                .then(response => {
                    console.log('📡 Ответ сервера:', response.status);
                    return response.json();
                })
                .then(data => {
                    console.log('📦 Данные от сервера:', data);
                    if (data.success && data.results) {
                        results = data.results;
                        renderAll();
                    } else {
                        console.error('❌ Ошибка:', data.error || 'Неизвестная ошибка');
                        document.body.innerHTML = `
                            <div style="padding: 20px; text-align: center;">
                                <h2 style="color: #f44336;">❌ Ошибка</h2>
                                <p>Результаты поиска не найдены.</p>
                                <p style="color: #666; font-size: 14px; margin-top: 20px;">
                                    Пожалуйста, выполните поиск заново в боте.
                                </p>
                                <p style="color: #999; font-size: 12px; margin-top: 10px;">
                                    User ID: ${userId}<br>
                                    Ошибка: ${data.error || 'Неизвестная ошибка'}
                                </p>
                            </div>
                        `;
                    }
                })
                .catch(error => {
                    console.error('❌ Ошибка при загрузке результатов:', error);
                    document.body.innerHTML = `
                        <div style="padding: 20px; text-align: center;">
                            <h2 style="color: #f44336;">❌ Ошибка</h2>
                            <p>Не удалось загрузить результаты поиска.</p>
                            <p style="color: #999; font-size: 12px; margin-top: 10px;">
                                ${error.message}
                            </p>
                        </div>
                    `;
                });
        }
        
        function renderAll() {
            if (!results) return;
            renderOffers(results.requested_article || {}, 'requested-content');
            renderOffers(results.in_stock || {}, 'in-stock-content');
            renderOffers(results.awaiting || {}, 'awaiting-content');
            
            // Инициализируем кнопки количества после рендеринга
            setTimeout(initQuantityButtons, 100);
        }
        
        // Загружаем результаты при загрузке страницы
        loadResults();
        
        function generateOfferId(offer) {
            const supplier = offer.supplier || '';
            const article = offer.article || offer.code || '';
            const brand = offer.brand || '';
            const price = offer.price || 0;
            const storeName = offer.store_name || '';
            const offerId = offer.offer_id || offer.stock_id || '';
            return `${supplier}_${article}_${brand}_${price}_${storeName}_${offerId}`;
        }
        
        function renderOffers(offers, containerId) {
            const container = document.getElementById(containerId);
            if (!offers || offers.length === 0) {
                container.innerHTML = '<p style="color: #999; text-align: center;">Нет предложений</p>';
                return;
            }
            
            let html = '';
            for (const brand in offers) {
                html += `<div class="brand-group">
                    <div class="brand-name">${brand}</div>`;
                
                offers[brand].forEach(offer => {
                    const offerId = generateOfferId(offer);
                    html += `
                        <div class="offer-card">
                            <div class="offer-header">
                                <div class="offer-name">
                                    ${offer.name || offer.code || 'N/A'}
                                    ${offer.is_original ? '<span class="badge badge-original">Оригинал</span>' : ''}
                                </div>
                                <div class="offer-price">${offer.price} ₽</div>
                            </div>
                            <div class="offer-info">
                                Артикул: ${offer.code || offer.article || 'N/A'}<br>
                                ${offer.store_name ? `Склад: ${offer.store_name}<br>` : ''}
                                ${offer.quantity !== undefined ? `В наличии: ${offer.quantity} шт.<br>` : ''}
                                Доставка: ${offer.delivery || 'N/A'}
                            </div>
                            <div class="offer-actions">
                                <div class="quantity-control">
                                    <button class="quantity-btn" id="minus-${offerId}" onclick="changeQuantity('${offerId}', -1)">-</button>
                                    <input type="number" class="quantity-input" id="qty-${offerId}" value="1" min="1" max="${offer.quantity !== undefined ? offer.quantity : ''}" data-max="${offer.quantity !== undefined ? offer.quantity : ''}">
                                    <button class="quantity-btn" id="plus-${offerId}" onclick="changeQuantity('${offerId}', 1)">+</button>
                                </div>
                                <button class="add-btn" onclick="addToCart('${offerId}')">В корзину</button>
                            </div>
                        </div>
                    `;
                });
                
                html += '</div>';
            }
            
            container.innerHTML = html;
        }
        
        function changeQuantity(offerId, delta) {
            const input = document.getElementById(`qty-${offerId}`);
            const currentValue = parseInt(input.value) || 1;
            const maxValue = parseInt(input.getAttribute('data-max')) || Infinity;
            const minValue = 1;
            
            let newValue = currentValue + delta;
            newValue = Math.max(minValue, Math.min(newValue, maxValue));
            input.value = newValue;
            
            // Обновляем состояние кнопок
            updateQuantityButtons(offerId, newValue, minValue, maxValue);
        }
        
        function updateQuantityButtons(offerId, currentValue, minValue, maxValue) {
            const minusBtn = document.getElementById(`minus-${offerId}`);
            const plusBtn = document.getElementById(`plus-${offerId}`);
            
            if (minusBtn) {
                minusBtn.disabled = (currentValue <= minValue);
                minusBtn.style.opacity = (currentValue <= minValue) ? '0.5' : '1';
                minusBtn.style.cursor = (currentValue <= minValue) ? 'not-allowed' : 'pointer';
            }
            
            if (plusBtn) {
                plusBtn.disabled = (currentValue >= maxValue);
                plusBtn.style.opacity = (currentValue >= maxValue) ? '0.5' : '1';
                plusBtn.style.cursor = (currentValue >= maxValue) ? 'not-allowed' : 'pointer';
            }
        }
        
        // Инициализация кнопок при загрузке
        function initQuantityButtons() {
            document.querySelectorAll('.quantity-input').forEach(input => {
                const offerId = input.id.replace('qty-', '');
                const currentValue = parseInt(input.value) || 1;
                const maxValue = parseInt(input.getAttribute('data-max')) || Infinity;
                const minValue = 1;
                updateQuantityButtons(offerId, currentValue, minValue, maxValue);
            });
        }
        
        async function addToCart(offerId) {
            // Находим offer по ID
            const offer = findOfferById(offerId);
            if (!offer) {
                alert('Товар не найден');
                return;
            }
            
            const quantity = parseInt(document.getElementById(`qty-${offerId}`).value);
            const maxQuantity = offer.quantity !== undefined ? offer.quantity : Infinity;
            
            if (quantity < 1) {
                alert('Количество не может быть меньше 1');
                return;
            }
            
            if (quantity > maxQuantity) {
                alert(`Максимальное количество на складе: ${maxQuantity} шт.`);
                document.getElementById(`qty-${offerId}`).value = maxQuantity;
                updateQuantityButtons(offerId, maxQuantity, 1, maxQuantity);
                return;
            }
            
            try {
                const response = await fetch('/api/add_to_cart', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: userId,
                        offer: offer,
                        quantity: quantity
                    })
                });
                
                const data = await response.json();
                if (data.success) {
                    alert(`Добавлено в корзину: ${quantity} шт.`);
                } else {
                    alert('Ошибка при добавлении в корзину');
                }
            } catch (error) {
                console.error('Error:', error);
                alert('Ошибка при добавлении в корзину');
            }
        }
        
        function findOfferById(offerId) {
            // Ищем во всех секциях
            const sections = ['requested_article', 'in_stock', 'awaiting'];
            for (const section of sections) {
                if (!results[section]) continue;
                for (const brand in results[section]) {
                    for (const offer of results[section][brand]) {
                        if (generateOfferId(offer) === offerId) {
                            return offer;
                        }
                    }
                }
            }
            return null;
        }
        
        // Рендерим результаты (если они уже загружены)
        if (finalResults) {
            renderAll();
        }
    </script>
</body>
</html>
"""

CART_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Корзина</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f5f5;
            padding: 10px;
        }
        .container { max-width: 100%; }
        .cart-item {
            background: white;
            border-radius: 12px;
            padding: 15px;
            margin-bottom: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        .item-header {
            display: flex;
            justify-content: space-between;
            margin-bottom: 10px;
        }
        .item-name { font-weight: 500; color: #333; }
        .item-price { font-size: 18px; font-weight: 600; color: #1976d2; }
        .item-info { font-size: 12px; color: #666; margin-bottom: 10px; }
        .item-actions {
            display: flex;
            align-items: center;
            justify-content: space-between;
        }
        .quantity-control {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .quantity-btn {
            width: 32px;
            height: 32px;
            border: 1px solid #ddd;
            background: white;
            border-radius: 4px;
            cursor: pointer;
            font-size: 18px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
        }
        .quantity-btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
            background: #f5f5f5;
        }
        .quantity-btn:hover:not(:disabled) {
            background: #e0e0e0;
        }
        .quantity-input {
            width: 50px;
            height: 32px;
            text-align: center;
            border: 1px solid #ddd;
            border-radius: 4px;
        }
        .remove-btn {
            background: #f44336;
            color: white;
            border: none;
            padding: 8px 16px;
            border-radius: 6px;
            cursor: pointer;
        }
        .total {
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-top: 20px;
            text-align: center;
            font-size: 20px;
            font-weight: 600;
        }
        .checkout-btn {
            background: #4caf50;
            color: white;
            border: none;
            padding: 15px 30px;
            border-radius: 8px;
            font-size: 18px;
            font-weight: 600;
            cursor: pointer;
            margin-top: 15px;
            width: 100%;
        }
        .checkout-btn:hover { background: #45a049; }
        .checkout-btn:disabled {
            background: #ccc;
            cursor: not-allowed;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1 style="margin-bottom: 20px;">🛒 Корзина</h1>
        <div id="cart-items"></div>
        <div id="cart-total" class="total"></div>
    </div>

    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <script>
        // Получаем user_id из URL или из Telegram WebApp API
        let userId = {{ user_id }};
        let cart = {{ cart | tojson }};
        
        // Если user_id не передан в URL, получаем из Telegram WebApp API
        if (!userId && window.Telegram && window.Telegram.WebApp) {
            const tg = window.Telegram.WebApp;
            tg.ready();
            
            // Пытаемся получить user_id из initData
            if (tg.initDataUnsafe && tg.initDataUnsafe.user) {
                userId = tg.initDataUnsafe.user.id;
            } else if (tg.initData) {
                // Парсим initData если нужно
                try {
                    const params = new URLSearchParams(tg.initData);
                    const userParam = params.get('user');
                    if (userParam) {
                        const user = JSON.parse(decodeURIComponent(userParam));
                        userId = user.id;
                    }
                } catch (e) {
                    console.error('Error parsing initData:', e);
                }
            }
        }
        
        // Если user_id все еще не найден, показываем ошибку
        if (!userId) {
            document.body.innerHTML = `
                <div style="padding: 20px; text-align: center;">
                    <h2 style="color: #f44336;">❌ Ошибка</h2>
                    <p>Не удалось определить пользователя.</p>
                    <p style="color: #666; font-size: 14px; margin-top: 20px;">
                        Пожалуйста, закройте WebView и попробуйте снова.
                    </p>
                </div>
            `;
            throw new Error('User ID not found');
        }
        
        // Если корзина не загружена, загружаем ее
        if (!cart || !cart.items || cart.items.length === 0) {
            loadCart();
        }
        
        // Функция для загрузки корзины
        function loadCart() {
            fetch(`/api/get_cart?user_id=${userId}`)
                .then(response => response.json())
                .then(data => {
                    if (data.success && data.cart) {
                        cart = data.cart;
                        renderCart();
                    } else {
                        cart = { items: [] };
                        renderCart();
                    }
                })
                .catch(error => {
                    console.error('Error loading cart:', error);
                    cart = { items: [] };
                    renderCart();
                });
        }
        
        function generateOfferId(offer) {
            const supplier = offer.supplier || '';
            const article = offer.article || offer.code || '';
            const brand = offer.brand || '';
            const price = offer.price || 0;
            const storeName = offer.store_name || '';
            const offerId = offer.offer_id || offer.stock_id || '';
            return `${supplier}_${article}_${brand}_${price}_${storeName}_${offerId}`;
        }
        
        function renderCart() {
            const container = document.getElementById('cart-items');
            const totalDiv = document.getElementById('cart-total');
            
            if (!cart.items || cart.items.length === 0) {
                container.innerHTML = '<p style="text-align: center; color: #999;">Корзина пуста</p>';
                totalDiv.innerHTML = 'Итого: 0 ₽';
                return;
            }
            
            let html = '';
            let total = 0;
            
            cart.items.forEach(item => {
                const offerId = generateOfferId(item);
                const itemTotal = (item.price || 0) * (item.quantity || 0);
                total += itemTotal;
                
                html += `
                    <div class="cart-item">
                        <div class="item-header">
                            <div class="item-name">${item.name || item.code || 'N/A'}</div>
                            <div class="item-price">${itemTotal} ₽</div>
                        </div>
                        <div class="item-info">
                            ${item.brand ? `Бренд: ${item.brand}<br>` : ''}
                            Артикул: ${item.code || item.article || 'N/A'}<br>
                            Цена за шт: ${item.price} ₽
                        </div>
                        <div class="item-actions">
                            <div class="quantity-control">
                                <button class="quantity-btn" onclick="updateQuantity('${offerId}', -1)">-</button>
                                <input type="number" class="quantity-input" id="qty-${offerId}" value="${item.quantity}" min="1">
                                <button class="quantity-btn" onclick="updateQuantity('${offerId}', 1)">+</button>
                            </div>
                            <button class="remove-btn" onclick="removeItem('${offerId}')">Удалить</button>
                        </div>
                    </div>
                `;
            });
            
            container.innerHTML = html;
            totalDiv.innerHTML = `
                <div>Итого: ${total} ₽</div>
                <button class="checkout-btn" onclick="checkout()">Оформить заказ</button>
            `;
            
            // Инициализируем кнопки количества в корзине
            setTimeout(() => {
                cart.items.forEach(item => {
                    const offerId = generateOfferId(item);
                    const input = document.getElementById(`qty-${offerId}`);
                    if (input) {
                        const currentValue = parseInt(input.value) || 1;
                        const maxValue = parseInt(input.getAttribute('data-max')) || Infinity;
                        const minValue = 1;
                        updateCartQuantityButtons(offerId, currentValue, minValue, maxValue);
                    }
                });
            }, 100);
        }
        
        async function checkout() {
            if (!cart.items || cart.items.length === 0) {
                alert('Корзина пуста');
                return;
            }
            
            if (!confirm(`Оформить заказ на сумму ${cart.total_price || 0} ₽?`)) {
                return;
            }
            
            const btn = document.querySelector('.checkout-btn');
            btn.disabled = true;
            btn.textContent = 'Оформление...';
            
            try {
                const response = await fetch('/api/create_order', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ user_id: userId })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    alert(`✅ Заказ оформлен!\n\nНомер заказа: ${data.order.order_number}\nСумма: ${data.order.total_price} ₽\n\nОжидайте подтверждения от менеджера.`);
                    // Закрываем WebView и обновляем корзину
                    if (window.Telegram && window.Telegram.WebApp) {
                        window.Telegram.WebApp.close();
                    } else {
                        location.reload();
                    }
                } else {
                    alert(`❌ Ошибка: ${data.error || 'Не удалось оформить заказ'}`);
                    btn.disabled = false;
                    btn.textContent = 'Оформить заказ';
                }
            } catch (error) {
                console.error('Error:', error);
                alert('❌ Ошибка при оформлении заказа');
                btn.disabled = false;
                btn.textContent = 'Оформить заказ';
            }
        }
        
        async function updateQuantity(offerId, delta) {
            const input = document.getElementById(`qty-${offerId}`);
            const currentQty = parseInt(input.value) || 1;
            const maxQty = parseInt(input.getAttribute('data-max')) || Infinity;
            const minQty = 1;
            
            let newQty = currentQty + delta;
            newQty = Math.max(minQty, Math.min(newQty, maxQty));
            
            if (newQty > maxQty) {
                alert(`Максимальное количество на складе: ${maxQty} шт.`);
                return;
            }
            
            // Обновляем состояние кнопок
            updateCartQuantityButtons(offerId, newQty, minQty, maxQty);
            
            try {
                const response = await fetch('/api/update_quantity', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: userId,
                        offer_id: offerId,
                        quantity: newQty
                    })
                });
                
                const data = await response.json();
                if (data.success) {
                    input.value = newQty;
                    location.reload(); // Обновляем страницу
                }
            } catch (error) {
                console.error('Error:', error);
            }
        }
        
        async function removeItem(offerId) {
            if (!confirm('Удалить товар из корзины?')) return;
            
            try {
                const response = await fetch('/api/remove_from_cart', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        user_id: userId,
                        offer_id: offerId
                    })
                });
                
                const data = await response.json();
                if (data.success) {
                    location.reload();
                }
            } catch (error) {
                console.error('Error:', error);
            }
        }
        
        // Рендерим корзину (если данные уже загружены)
        if (cart && cart.items && cart.items.length > 0) {
            renderCart();
        } else if (userId) {
            // Загружаем корзину с сервера
            loadCart();
        }
    </script>
</body>
</html>
"""

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

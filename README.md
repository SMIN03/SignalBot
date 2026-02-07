# SignalBot

یک ربات تحلیل‌گر چندوجهی برای ترکیب سیگنال‌های کریپتو، طلا، بورس و نفت است. این نسخه یک هسته‌ی تحلیل سبک ارائه می‌دهد که داده‌های قیمتی را دریافت کرده و خلاصه‌ای از روند، درصد تغییر، نوسان و سطح ریسک را تولید می‌کند.

## اجرای سریع

```bash
python main.py --input examples/sample_input.json
```

## بک‌تست سریع

```bash
python backtest.py --input examples/backtest_input.json --window 5 --forward-steps 3
```

## اجرای دوره‌ای (هر چند ساعت یک‌بار)

ابتدا بک‌تست را اجرا کنید، سپس تحلیل دوره‌ای را با فاصله زمانی دلخواه دریافت کنید.

```bash
python schedule.py --input examples/sample_input.json --backtest-first --interval-hours 4 --iterations 3
```

> این اسکریپت در حال حاضر داده را از فایل JSON می‌خواند. برای اتصال به بازار واقعی باید
> ورودی را از API بروکر/صرافی به همین قالب تبدیل کنید و فایل را به‌روزرسانی کنید.

## اتصال به بازار واقعی (مرحله بعد از بک‌تست)

برای اتصال زنده، ابتدا لیست منابع قیمت را در یک فایل JSON تعریف کنید و سپس اسنپ‌شات زنده بسازید.

```bash
python live_fetch.py --sources examples/live_sources.json --output live_snapshot.json
python schedule.py --input live_snapshot.json --interval-hours 4 --iterations 3
```

نمونه قالب منابع زنده:

```json
{
  "sources": [
    {
      "symbol": "BTCUSDT",
      "asset_type": "crypto",
      "horizon": "کوتاه مدت",
      "endpoint": "https://api.binance.com/api/v3/ticker/price?symbol=BTCUSDT",
      "json_path": "price"
    }
  ]
}
```

> برای توبیت، آمارکتس یا سایر منابع، کافی است `endpoint` و `json_path` را با API خودتان جایگزین کنید.

## استفاده از API عمومی رایگان (Binance) برای تایم‌فریم‌های ۱۵ دقیقه به بالا

در صورت نداشتن کلید API، می‌توانید از داده‌های عمومی بایننس استفاده کنید و تایم‌فریم‌های
۱۵ دقیقه، ۱ ساعت، ۴ ساعت و روزانه را هم‌زمان بگیرید.

```bash
python public_fetch.py --sources examples/public_sources.json --output public_snapshot.json
python schedule.py --input public_snapshot.json --interval-hours 4 --iterations 3
```

نمونه تنظیمات:

```json
{
  "sources": [
    {
      "symbol": "BTCUSDT",
      "asset_type": "crypto",
      "horizon": "میان مدت",
      "intervals": ["15m", "1h", "4h", "1d"],
      "limit": 200
    }
  ]
}
```

## اتصال به صرافی توبیت (قابل تنظیم با کلید API)

برای استفاده از توبیت، کلیدها را در متغیرهای محیطی قرار دهید و فایل تنظیمات را اجرا کنید.

```bash
export TOOBIT_API_KEY="YOUR_KEY"
export TOOBIT_API_SECRET="YOUR_SECRET"
python exchange_fetch.py --sources examples/toobit_sources.json --output exchange_snapshot.json
python schedule.py --input exchange_snapshot.json --interval-hours 4 --iterations 3
```

نمونه تنظیمات توبیت:

```json
{
  "sources": [
    {
      "name": "toobit",
      "base_url": "https://api.toobit.com",
      "endpoint": "/api/v1/market/klines",
      "symbol": "BTCUSDT",
      "intervals": ["15m", "1h", "4h", "1d"],
      "limit": 200,
      "api_key_env": "TOOBIT_API_KEY",
      "api_secret_env": "TOOBIT_API_SECRET",
      "api_key_header": "X-API-KEY",
      "json_path": "data",
      "close_index": 4
    }
  ]
}
```

> اگر مسیرها یا پارامترها در API توبیت متفاوت بود، کافی است `endpoint`، `json_path` و `api_key_header` را مطابق مستندات رسمی توبیت تنظیم کنید.

## اتصال به منبع معتبر جهانی طلا و نقره (Metals-API)

برای طلا و نقره، از Metals-API استفاده می‌کنیم. کلید را در متغیر محیطی قرار دهید:

```bash
export METALS_API_KEY="YOUR_KEY"
python metal_fetch.py --source examples/metals_source.json --seed-history --output metals_snapshot.json
python schedule.py --input metals_snapshot.json --interval-hours 4 --iterations 3
```

نمونه تنظیمات Metals-API:

```json
{
  "base_url": "https://metals-api.com/api/latest",
  "access_key_env": "METALS_API_KEY",
  "symbols": ["XAU", "XAG"],
  "base": "USD",
  "json_path": "rates",
  "history": {
    "base_url": "https://metals-api.com/api/timeseries",
    "json_path": "rates",
    "start_date": "2024-01-01",
    "end_date": "2024-01-31"
  }
}
```

> نمونه فایل تست آفلاین: `examples/metals_mock.json` و `examples/metals_timeseries_mock.json`

## اتصال به خبر و سنتیمنت

برای اضافه‌کردن خبر، یک منبع خبری تعریف کنید و خلاصه‌ی سنتیمنت بسازید:

```bash
python news_fetch.py --sources examples/news_sources.json --output news_summary.json
python schedule.py --input examples/sample_input.json --interval-hours 4 --iterations 3 --news-sources examples/news_sources.json
```

نمونه قالب منابع خبری:

```json
{
  "sources": [
    {
      "name": "market-news",
      "endpoint": "https://your-news-api/endpoint",
      "json_path": "articles",
      "title_path": "title"
    }
  ]
}
```

> برای منابع خبری واقعی، کافی است `endpoint` و مسیرهای JSON را مطابق خروجی API تنظیم کنید.

### تاریخچه خبر برای تحلیل قوی‌تر
برای اینکه تحلیل به جای یک نقطه خبر، از روند خبر استفاده کند، `schedule.py` یک کش تاریخچه‌ی خبر می‌سازد:

```bash
python schedule.py --input examples/sample_input.json --interval-hours 4 --iterations 3 --news-sources examples/news_sources.json --news-cache news_cache.json --news-max-points 120
```

این خروجی شامل `news_context` است که میانگین و روند امتیاز سنتیمنت را از روی تاریخچه نشان می‌دهد.

## اتصال تلگرام (تعامل با ربات)

برای دریافت تحلیل در تلگرام و درخواست تحلیل با پیام، از اسکریپت `telegram_bot.py` استفاده کنید.

```bash
export TELEGRAM_BOT_TOKEN="YOUR_TOKEN"
python telegram_bot.py --config examples/telegram_bot_config.json
```

دستورات تلگرام:
- `/help` راهنما
- `/list` لیست کلیدهای قابل تحلیل
- `/analyze gold` یا `/analyze BTC` برای تحلیل نمادها
- `/backtest BTC` برای بک‌تست سریع روی همان منبع داده

در `examples/telegram_bot_config.json` می‌توانید منابع و نگاشت نمادها را مشخص کنید.
همچنین با فیلد `message_template` می‌توانید قالب خروجی پیام را مثل نمونه کانال خودتان تنظیم کنید.
برای ارسال همزمان به کانال، `post_to_channel` را فعال و `channel_chat_id` را تنظیم کنید.
می‌توانید با `static_fields` مقادیر ثابتی مثل برچسب‌ها یا درصد حجم را به قالب تزریق کنید.
تنظیمات بک‌تست سریع نیز در `backtest` قابل تنظیم است.

## فرمت ورودی

```json
{
  "portfolio_name": "نام پرتفوی",
  "generated_at": "2024-05-15",
  "assets": [
    {
      "symbol": "BTC",
      "asset_type": "crypto",
      "horizon": "کوتاه مدت",
      "prices": [68000, 69500, 70250]
    }
  ]
}
```

## خروجی نمونه

خروجی شامل لیست نتایج است که برای هر دارایی یک خلاصه تحلیلی به فارسی ارائه می‌دهد.

```json
{
  "portfolio_name": "نمونه چندوجهی",
  "generated_at": "2024-05-15",
  "results": [
    {
      "symbol": "BTC",
      "asset_type": "crypto",
      "horizon": "کوتاه مدت",
      "trend": "up",
      "change_percent": 4.41,
      "volatility_percent": 1.44,
      "risk_level": "low",
      "signal": "buy",
      "signal_reason": "شتاب مثبت و ریسک قابل‌قبول ثبت شد.",
      "basis": "سیگنال بر اساس تغییر درصدی قیمت، نوسان تاریخی و برچسب روند در افق کوتاه مدت تولید شده است؛ تغییر 4.41%، نوسان 1.44%، ریسک low، روند up، RSI 62.4 و ATR≈480.12. سطوح ورود/خروج نیز به‌صورت قاعده‌محور از نوسان تاریخی تخمین زده شده‌اند.",
      "confidence": 0.7,
      "filters": ["RSI=62.4"],
      "entry_price": 71000.0,
      "stop_loss": 70346.0,
      "take_profits": [71852.0, 72704.0, 73556.0],
      "leverage": "2x-4x",
      "risk_percent": 1.0,
      "exit_note": "حد ضرر زیر قیمت ورود و تی‌پی‌های سه‌پله‌ای بالاتر قرار گرفت.",
      "summary": "Momentum مثبت با ریسک پایین در افق کوتاه مدت."
    }
  ]
}
```

## خروجی بک‌تست

بک‌تست خروجی خلاصه‌ی عملکرد هر دارایی را بر اساس سیگنال‌های تولید شده نشان می‌دهد.

```json
{
  "portfolio_name": "نمونه بک‌تست",
  "generated_at": "2024-05-15",
  "window": 5,
  "forward_steps": 3,
  "summaries": [
    {
      "symbol": "BTC",
      "asset_type": "crypto",
      "horizon": "کوتاه مدت",
      "window": 5,
      "forward_steps": 3,
      "total_trades": 8,
      "win_rate": 62.5,
      "avg_return_percent": 1.04,
      "best_trade_percent": 2.15,
      "worst_trade_percent": -0.84
    }
  ]
}
```

## توسعه بیشتر

- افزودن فید داده زنده
- ماژول خبر و سنتیمنت
- وزن‌دهی و ساخت امتیاز ترکیبی بین دارایی‌ها
- اتصال به تلگرام برای ارسال سیگنال‌ها

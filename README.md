# Family Culture Bot

Configurable Telegram bot that helps families find suitable cultural activities for children by city, neighbourhood, age, date and budget.

The first profile reproduces the existing weekly search for Chloe in Madrid:

- home area: Valdebebas;
- nearby areas: Hortaleza and Sanchinarro;
- child age: 4;
- priority: free or inexpensive activities from libraries, Ayuntamiento de Madrid, municipal cultural centres and museums;
- only events with reliable date, location and age suitability;
- useful details: price, tickets, registration method, deadlines, eligibility rules and an official link;
- no repeated recommendations.

## Planned user flow

1. A family starts the Telegram bot.
2. The bot asks for city, home neighbourhood, nearby areas, child ages, preferred dates and maximum price.
3. The bot searches trusted local sources and normalises the results.
4. It filters out expired, duplicate or age-incompatible events.
5. It ranks the remaining events by source trust, distance, price and completeness.
6. Groq generates a short, friendly explanation without inventing missing facts.

## Technology direction

- Python
- Telegram Bot API
- Groq API for language generation
- configurable YAML profiles and source catalogue
- SQLite initially for user preferences, seen events and deduplication

Telegram itself does not charge for creating or using a bot. Groq has a free developer tier, subject to its current limits. Hosting may still require a free-tier service or a paid service later.

## Configuration

Copy the example files when implementation starts:

```bash
cp .env.example .env
cp config/profiles.example.yml config/profiles.yml
```

Never commit `.env` or real bot/API tokens.

## Status

Project foundation created. The next step is to define the MVP and implement Telegram onboarding, source adapters, filtering/ranking and Groq response generation.

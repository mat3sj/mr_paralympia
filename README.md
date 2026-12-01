# Mr. Paralympia

Paralympionici trénují roky, padají a znovu vstávají, a stejně nastoupí. My máme problém s deseti kliky.
Tahle aplikace hlídá, jestli to vydržíme aspoň do jara: každý den o pět bodů víc, tři zaváhání a končíš.
Kdo zůstane poslední, je Mr. Paralympia.

## Jak to funguje

- Registrace e-mailem a heslem (s ověřením e-mailu a Cloudflare Turnstile proti botům) nebo přes Google.
  Každý nový účet musí schválit admin.
- Hráč se přihlásí do výzvy, zaplatí startovné přes QR Platbu a zapisovat může, až admin platbu potvrdí.
- Denní minimum = `base_points + daily_increment × (den − 1)`. Během adaptace se nesplnění netrestá,
  potom je každý den pod minimem (i prázdný) strike. Den jde upravovat ještě `edit_days` dní,
  třetí strike vyřadí hráče, až se jeho den zamkne. Dny, které se zamkly dřív, než admin potvrdil platbu,
  se jako strike nepočítají.
- Výzva končí, když zůstane jediný hráč. Když všichni zbývající vypadnou ve stejný den, dělí se o výhru.
- Striky, vyřazení ani konec se neukládají, počítají se ze záznamů při každém zobrazení
  (`challenges/standings.py`).
- Aktuální výzva je ta s nejpozdějším startem. Novou jde založit v Django adminu, až ta předchozí skončí
  (nebo když po konci přihlašování nemá aspoň dva zaplacené hráče, takže skončit nemůže).
- První výzvu (start 1. 1. 2027) zakládá datová migrace `challenges/migrations/0002_challenge_2027.py`.
- Čeština je výchozí, angličtinu si uživatel přepne ručně. Jazyk prohlížeče se ignoruje.

## Lokální vývoj

Potřebuješ Python 3.13 a `gettext` (kvůli překladům).

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export DJANGO_DEBUG=1
python manage.py compilemessages
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Bez `POSTGRES_DB` běží na SQLite, bez `EMAIL_HOST_USER` se e-maily vypisují do konzole
a bez obou klíčů `TURNSTILE_SITE_KEY` a `TURNSTILE_SECRET_KEY` se ochrana proti botům přeskočí
(vyplněný jen jeden z nich aplikace odmítne).

Po změně textů:

```bash
python manage.py makemessages -l cs -l en --ignore='*/migrations/*'
python manage.py compilemessages
```

## Nasazení na DigitalOcean

Droplet sdílí víc webů (třeba i Střediskový zpěvník), takže porty 80 a 443 drží jeden společný Caddy.
Ten pro každou subdoménu sám získá a obnovuje HTTPS certifikát a požadavky pošle dál. Tahle aplikace
poslouchá jen na `127.0.0.1:8001`, kde Caddy z `docker-compose.yml` servíruje nahrané fotky a zbytek
předává Djangu.

1. U domény nastav A záznam subdomény na IP dropletu.
2. Na dropletu (s Dockerem):

   ```bash
   git clone https://github.com/mat3sj/mr_paralympia.git /srv/mr_paralympia
   cd /srv/mr_paralympia
   cp .env.example .env   # a vyplň
   docker compose up -d --build
   docker compose exec web python manage.py createsuperuser
   ```

3. Společný Caddy stačí na dropletu založit jednou, v `/srv/edge`. `docker-compose.yml`:

   ```yaml
   services:
     caddy:
       image: caddy:2
       restart: unless-stopped
       network_mode: host   # aby viděl na 127.0.0.1:8001 a další weby
       volumes:
         - ./Caddyfile:/etc/caddy/Caddyfile:ro
         - data:/data
         - config:/config
   volumes:
     data:
     config:
   ```

   a `Caddyfile` s blokem pro každý web:

   ```
   paralympia.example.cz {
   	reverse_proxy 127.0.0.1:8001
   }
   ```

   Spustí se přes `docker compose up -d`, po úpravě `Caddyfile` stačí `docker compose restart caddy`.
4. E-maily jdou přes Brevo na portu 2525, protože DigitalOcean blokuje obvyklé SMTP porty. V Brevu ověř
   doménu odesílatele (DNS záznamy, které Brevo ukáže, včetně DMARC), vygeneruj SMTP klíč a do `.env` vyplň
   `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` a `EMAIL_FROM`. Zkouška:
   `docker compose exec web python manage.py sendtestemail --admins`.
5. Aktualizace: `git pull && docker compose up -d --build`. Když se změnil `Caddyfile` v repu,
   ještě `docker compose restart caddy`.
6. Záloha databáze každou noc (`crontab -e`):

   ```
   0 3 * * * cd /srv/mr_paralympia && docker compose exec -T db pg_dump -U paralympia paralympia | gzip > /srv/backups/paralympia-$(date +\%F).sql.gz
   ```

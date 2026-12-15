# Модель данных

Система ведёт учёт вымышленных дел, эпизодов, признаков, доказательств, экспертиз и кандидатов на связь. Совпадение признаков служит поводом для проверки. Результат проверки фиксирует пользователь.

~~~mermaid
erDiagram
    CASES ||--o{ EPISODES : contains
    SCENES ||--o{ EPISODES : locates
    EPISODES ||--o{ EPISODE_INDICATORS : describes
    INDICATORS ||--o{ EPISODE_INDICATORS : classifies
    EPISODES ||--o{ LINK_REVIEWS : lower_id
    EPISODES ||--o{ LINK_REVIEWS : higher_id
    EPISODES ||--o{ EVIDENCE : yields
    EVIDENCE ||--o{ EXAMINATIONS : undergoes
    EXAMINATIONS ||--o| EXAMINATION_CONCLUSIONS : produces
    CASES {
        bigint id PK
        text case_number UK
        date registered_on
        text status
    }
    SCENES {
        bigint id PK
        text address
        text district
        text place_type
        numeric latitude
        numeric longitude
    }
    EPISODES {
        bigint id PK
        bigint case_id FK
        bigint scene_id FK
        timestamptz occurred_at
        text category
        text description
    }
    INDICATORS {
        bigint id PK
        text category
        text name
        text description
    }
    EPISODE_INDICATORS {
        bigint episode_id PK,FK
        bigint indicator_id PK,FK
        text rationale
    }
    LINK_REVIEWS {
        bigint id PK
        bigint episode_low_id FK
        bigint episode_high_id FK
        text rationale
        text status
        timestamptz opened_at
        timestamptz closed_at
        text result
        text comment
    }
    EVIDENCE {
        bigint id PK
        bigint episode_id FK
        text inventory_number UK
        text kind
        date collected_on
        text description
    }
    EXAMINATIONS {
        bigint id PK
        bigint evidence_id FK
        text kind
        date requested_on
        date due_on
        date finished_on
        text status
    }
    EXAMINATION_CONCLUSIONS {
        bigint examination_id PK,FK
        text summary
    }
~~~

## Функциональные зависимости

- В делах `id` и альтернативный ключ `case_number` определяют дату регистрации и статус.
- В местах `id` и пара `(district, address)` определяют тип места и координаты. Адрес в учебном справочнике записывается внутри района.
- В эпизодах `id` определяет ссылки на дело и место, время, категорию и описание. Адрес и номер дела берутся через соединение.
- В признаках `id` и пара `(category, name)` определяют описание. В таблице связи обоснование зависит от всей пары `(episode_id, indicator_id)`.
- В проверках `id` и каноническая пара эпизодов определяют состояние, обоснование и результат. В доказательствах `id` и `inventory_number` определяют эпизод и реквизиты.
- В экспертизах `id` определяет доказательство, вид, даты и состояние. В заключениях `examination_id` определяет текст.

Предметные атрибуты зависят от ключей своих отношений. Технический вычисляемый столбец `examination_status` всегда равен `completed` и нужен составному внешнему ключу. Его значение задаёт СУБД. Представления и материализованные агрегаты относятся к чтению, а JSON-снимки в аудите сохраняют исторические значения.

## Целостность

1. У проверки два разных эпизода в возрастающем порядке. Уникальность пары задана в БД. Для закрытой проверки обязательны результат, время и комментарий. Триггер защищает закрытый результат.
2. У одного доказательства может быть лишь одна активная экспертиза данного вида. Дата срока и дата завершения проверяются относительно даты назначения.
3. Только завершённая экспертиза может иметь заключение. Составной FK проверяет состояние, а отложенный триггер требует наличия заключения к COMMIT. PK заключения ограничивает их число одним. Текст фиксируется при завершении.
4. Координаты места заполняются парой и проверяются по допустимым диапазонам.

Заключения, экспертизы, доказательства и проверки сохраняют ссылочную историю. Основные FK используют `ON DELETE RESTRICT`. Назначенные эпизоду признаки зависят от него целиком и удаляются при удалении самого эпизода. PK — стабильные идентификаторы; используется стандартное `ON UPDATE NO ACTION` либо явный `RESTRICT` для состояния в составном FK. Триггеры аудита на доказательствах и проверках записывают время, операцию, роль сессии и снимки данных в той же транзакции.

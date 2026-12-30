# ru-RU · Русский

## Address and UI grammar

Use neutral «вы» with plural verbs for a general audience. Keep «ты»
when the product consistently uses it. Capitalized «Вы» suits individual
correspondence more than a generic screen. Omit the pronoun where the
imperative already identifies the reader. Compare «Введите код» with
«Вам необходимо ввести ваш код».

- Use a noun for a destination («Загрузки»), an infinitive for an action
  («Скачать файл»), and an imperative for a direction («Выберите файл»).
  Check direction carefully. «Скачать» retrieves a file, «Загрузить на сервер»
  sends one. «Сохранить» may be a separate action.
- Bind prepositions to the actual case. «Перейти к оплате», «Выйти из
  аккаунта», «Нет доступа к папке». A glossary entry in the nominative
  needs contextual forms. For «папка» expect «в папку» for movement and
  «в папке» for location. Never append a guessed ending to a variable.
- Check aspect and agreement. «Сохранить» requests a single save,
  «Сохранять автоматически» names a recurring setting. «Заметка сохранена»,
  «Файл сохранён», «Изменения сохранены» depend on the noun. Avoid guessing
  a person’s gender from a name. «Вход выполнен» works for a success
  banner without requiring «Ты вошёл» or «Ты вошла».
- Keep approved loanwords. Replace jargon like «зашерить» with
  «Поделиться» in a neutral app. Distinguish sharing a link from granting
  access. Translate “Apply” as «Применить» for filters and «Подать заявку»
  for an application.

## Counts, typography and formats

For cardinals without displayed fractional digits, use `one` for endings
in 1 except 11, `few` for 2–4 except 12–14, and `many` for the rest.
Use `other` for visible decimals, including 1,0. Read the whole phrase.
«1 файл», «22 файла», «0 файлов», «11 файлов», «114 файлов», «1,5 файла»
test the simple count. Under «к» the pattern changes to «к 1 файлу»,
«к 2 файлам», «к 5 файлам». Check verb and adjective agreement at the
boundaries. Compare «Осталась 21 новая запись», «Осталось 22 новые записи»
and «Осталось 25 новых записей». A fixed «одна» would lose the count at 21.
Choose a count label like «Выбрано файлов: %d» only if that meaning,
format and argument already fit the component.

Use sentence case and «ёлочки» in prose. Retain ё where it distinguishes
meaning («все» and «всё»), in names and according to house style. Bind units
to numbers. Typical displays include «12 345,60 ₽», «4,5 км», «05.03.2027»,
«5 марта» and «16:30». Use the genitive month in a full date, nominative in
a standalone month header. Keep the actual currency and units. Let the app
format dynamic values. Never edit identifiers or placeholder syntax to
match typography.

## Screen checks

| Situation | Problem wording | Better when the stated action is available |
|---|---|---|
| Retry a failed file save | «Произошла ошибка при осуществлении сохранения» | «Не удалось сохранить файл. Повторите попытку.» |
| First project | «Давайте приступим к созданию вашего первого проекта» | «Создайте первый проект» |
| Sign in with an existing account | «Зарегистрироваться» | «Войти» |
| Subscription management opens a settings screen | «Отменить подписку» | «Управлять подпиской» |
| Restore earlier purchases | «Купить повторно» | «Восстановить покупки» |

Preserve the distinction between «каждый месяц» and «за год», the trial
deadline, automatic renewal and any remaining access after cancellation.
Check timing with the actual event. «Спишем через 7 дней» places the charge
after a delay. «Спишем в течение 7 дней» allows an earlier charge. Keep
«до 500 ₽» distinct from a guaranteed «500 ₽».

[CLDR 49 Russian formats](https://www.unicode.org/cldr/charts/49/summary/ru.html) ·
[Cardinals](https://www.unicode.org/cldr/charts/49/supplemental/language_plural_rules.html#ru) ·
[Foundation formatting](https://developer.apple.com/documentation/foundation/formatstyle)

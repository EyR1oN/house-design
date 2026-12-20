# Робота з двох ноутбуків

## Перший запуск і перехід з LFS

Для онлайн-перегляду достатньо [посилання на будинок](https://eyr1on.github.io/house-design/). Для локальної роботи встановіть Git та Python 3.10 або новіший. Для редагування моделі потрібен Blender 4.5 LTS.

**Windows.** Завантажте [Setup_House.cmd](https://github.com/EyR1oN/house-design/releases/download/house-assets-r64/Setup_House.cmd) в окрему папку та запустіть його. Інсталятор створить поруч папку `house-design-releases` і запустить `Update_House.cmd`. За першого встановлення знадобиться приблизно 1,9 ГБ трафіку. Необхідні моделі й бібліотеки завантажуються автоматично. Git LFS та ручне перенесення ZIP не потрібні.

Для переходу зі старого клону з LFS залиште його як резервну копію та використайте нову папку. Клон із попередньою версією `Update_House.cmd` достатньо оновити цією командою після закриття Blender. Якщо у вас є локальні правки, спочатку збережіть окрему копію.

Замість інсталятора можна виконати в терміналі:

```powershell
git clone https://github.com/EyR1oN/house-design.git house-design-releases
cd house-design-releases
.\Update_House.cmd
```

На інших системах після клонування в папці проєкту запустіть `python3 automation/house_assets.py sync`. Щоб перевірити файли, використовуйте `python automation/house_assets.py verify`. Оригінальні креслення не входять у релізи. Вони не потрібні для запуску чи редагування моделі.

Відкрийте `House_Browser_Viewer/House_Viewer.html`. Для роботи в Blender відкрийте `House_Library_Design/House_Library_Design.blend`. Після завантаження можна працювати офлайн. Звичайний архів Source code на GitHub містить лише частину проєкту.

## Перед редагуванням

Закрийте Blender. На основній гілці запустіть `Update_House.cmd` або `python automation/house_assets.py update`. Команда перевіряє місцеві зміни, виконує лише fast-forward, завантажує потрібні архіви, звіряє SHA-256 і збирає автономний переглядач. Раніше встановлені файли перед заміною копіюються в `.local-preview/house-assets/before-*`. Звичайний `git status` не показує зміни бінарних матеріалів. Перевіряйте їх окремо:

```powershell
python automation/house_assets.py verify
```

Після ручного переходу на іншу гілку або перерваного завантаження виконайте `python automation/house_assets.py sync`. За конфлікту збережіть локальну роботу окремо та порівняйте її з версією колеги. Два файли Blender автоматично об’єднати неможливо. Не редагуйте один будинок на обох ноутбуках одночасно.

## Якщо репозиторій стане приватним

Для завантаження приватних вкладень встановіть GitHub CLI та авторизуйтеся через `gh auth login` обліковим записом із доступом до проєкту. Відкрийте PowerShell у папці клону та виконайте:

```powershell
$env:HOUSE_RELEASES_GH = "1"
.\Update_House.cmd
```

Цей параметр діє до закриття вікна. Не записуйте токени у файли проєкту. Доступність сайту Pages залежить від тарифу і видимості репозиторію.

## Публікація нових матеріалів

1. Створіть робочу гілку, збережіть модель і закрийте Blender. Оновіть експорти, рендери, освітлення за потреби й документацію. Перевірте переглядач. Не запускайте старі міграції на чинному файлі.
2. Для зміни бінарних матеріалів виберіть новий унікальний тег, наприклад `house-assets-r65`. Перевірте вміст перед публікацією. Оригінальні PDF та каталог `references` не додавайте, зокрема всередині архівів. До публічного репозиторію додавайте тільки дозволені для поширення матеріали. `prepare` збирає лише змінені файли з переліку, для нових передайте `--add відносний/шлях.png`. Оновлення самого коду не потребує нового релізу.
3. Виконайте з кореня проєкту (GitHub CLI з правом запису):

```powershell
$tag = "house-assets-r65"
python automation/house_assets.py prepare $tag
python automation/house_assets.py verify
python automation/build_viewer.py
git add -A
python automation/portable_manifest.py
git add House_Library_Design/data/portable_manifest.json
git diff --cached --stat
git commit -m "Update house models and exports"
git push -u origin HEAD
$files = (Get-ChildItem -File ".local-preview/house-assets/$tag").FullName
gh release create $tag @files --target (git rev-parse HEAD) --title $tag --notes "House design assets" --draft
```

4. У GitHub звірте вкладення чернетки та опублікуйте її. Відкрийте PR і перевірте `sync` у чистій копії гілки перед злиттям. У разі помилки завантаження доповніть чернетку відсутніми файлами. Не замінюйте вже опубліковані архіви. Після злиття перевірте GitHub Pages та `build-info.json` на сайті.
5. Поверніться на main і виконайте `Update_House.cmd`. Після злиття змін на іншому ноутбуці також запустіть цю команду.

Кожна версія `house-assets.json` фіксує точний тег, архів, довжину та контрольну суму кожного файлу. Різні рядки можуть посилатися на різні релізи. Зберігайте попередні релізи. Давні коміти до переходу все ще використовують LFS.

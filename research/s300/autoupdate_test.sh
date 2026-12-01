#!/bin/bash
# Тест bot/autoupdate.sh в песочнице: «сервер» — клон временного репозитория, systemctl подменён.
# Запуск из корня репозитория: bash research/s300/autoupdate_test.sh
set -u
SRC="$(pwd)/bot/autoupdate.sh"
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
fails=0
check() { if [ "$1" = "$2" ]; then echo "OK   $3"; else echo "FAIL $3 (получено «$1», ждали «$2»)"; fails=$((fails+1)); fi; }
export GIT_AUTHOR_NAME=t GIT_AUTHOR_EMAIL=t@t GIT_COMMITTER_NAME=t GIT_COMMITTER_EMAIL=t@t
mkdir -p "$W/bin"; cat > "$W/bin/systemctl" <<'SH'
#!/bin/bash
echo "$*" >> "$SYSTEMCTL_LOG"
[ "$1" = "--user" ] && [ "$2" = "cat" ] && exit 1
exit 0
SH
chmod +x "$W/bin/systemctl"; export SYSTEMCTL_LOG="$W/systemctl.log"; : > "$SYSTEMCTL_LOG"
export PATH="$W/bin:$PATH" HOME="$W/home"; mkdir -p "$HOME"
git init -q --bare "$W/origin.git"
git clone -q "$W/origin.git" "$W/dev" 2>/dev/null; cd "$W/dev"; git checkout -q -b main
mkdir bot research; echo "x = 1" > bot/scanner.py; echo "y = 1" > bot/trader.py; cp "$SRC" bot/autoupdate.sh
echo "[Unit]" > bot/margin-scanner.service; printf '0xaaa\tBinance\tHot 1\n' > bot/cex_labels.tsv; echo r1 > research/note.md
git add -A; git commit -q -m "начало"; git push -q origin main
git clone -q -b main "$W/origin.git" "$W/server"
run() { (cd "$W/server" && bash bot/autoupdate.sh 2>&1); }
restarts() { grep -c "restart margin-scanner" "$SYSTEMCTL_LOG"; }
push() { (cd "$W/dev" && git add -A && git commit -q -m "$1" && git push -q origin main); }

out=$(run); check "$(restarts)" "0" "1. нет изменений — без перезапуска"
echo r2 > "$W/dev/research/note.md"; push "только исследования"
out=$(run); check "$(restarts)" "0" "2. изменились только исследования — без перезапуска"
printf '0xaaa\tBinance\tHot 1\n0xbbb\tBinance\tHot 2\n' > "$W/dev/bot/cex_labels.tsv"; push "только метки"
out=$(run); check "$(restarts)" "0" "3. только метки — без перезапуска"
check "$(grep -c 0xbbb "$W/server/bot/cex_labels.tsv")" "1" "3. метки на сервере обновлены"
check "$(echo "$out" | grep -c 'обновлены файлы данных')" "1" "3. строка об обновлении данных"
out=$(run); check "$(echo "$out" | grep -c 'обновлены файлы данных')" "0" "3б. повторный запуск — тихо"
echo "x = 2" > "$W/dev/bot/scanner.py"; push "код"
out=$(run); check "$(restarts)" "1" "4. изменился код — перезапуск"
check "$(cat "$W/server/bot/scanner.py")" "x = 2" "4. код на сервере обновлён"
# режим «быстрая перемотка не удалась»: локальная правка отслеживаемого файла мешает слиянию
echo local > "$W/server/research/note.md"
echo r3 > "$W/dev/research/note.md"; echo "x = 3" > "$W/dev/bot/scanner.py"
printf '0xaaa\tBinance\tHot 1\n0xbbb\tBinance\tHot 2\n0xccc\tBinance\tHot 3\n' > "$W/dev/bot/cex_labels.tsv"; push "код и метки, перемотка не пройдёт"
out=$(run); check "$(restarts)" "2" "5. перемотка не удалась — код забран, перезапуск"
check "$(cat "$W/server/bot/scanner.py")" "x = 3" "5. код обновлён без перемотки"
check "$(grep -c 0xccc "$W/server/bot/cex_labels.tsv")" "1" "5. метки пришли вместе с кодом и без перемотки"
check "$(cat "$W/server/research/note.md")" "local" "5. локальная правка не тронута"
printf '0xaaa\tBinance\tHot 1\n0xddd\tBinance\tHot 4\n' > "$W/dev/bot/cex_labels.tsv"; push "только метки, перемотка не пройдёт"
out=$(run); check "$(restarts)" "2" "6. только метки без перемотки — без перезапуска"
check "$(grep -c 0xddd "$W/server/bot/cex_labels.tsv")" "1" "6. метки обновлены без перемотки"
out=$(run); check "$(echo "$out" | grep -c 'обновлены файлы данных')" "0" "6б. повторный запуск — тихо"
# старый файл меток при HEAD = origin/main (так было после перемотки старым скриптом, который забирал только код)
printf 'старые метки\n' > "$W/server/bot/cex_labels.tsv"
out=$(run); check "$(grep -c 0xddd "$W/server/bot/cex_labels.tsv")" "1" "7. устаревший файл меток при том же HEAD — исправлен"
check "$(restarts)" "2" "7. без перезапуска"
rm "$W/server/bot/cex_labels.tsv"
out=$(run); check "$(grep -c 0xddd "$W/server/bot/cex_labels.tsv" 2>/dev/null)" "1" "8. файла меток нет — восстановлен"
# синтаксическая ошибка в новом коде — служба не перезапускается
echo "x = (" > "$W/dev/bot/scanner.py"; push "сломанный код"
out=$(run); check "$(restarts)" "2" "9. синтаксическая ошибка — без перезапуска"
check "$(echo "$out" | grep -c 'синтаксическая ошибка')" "1" "9. строка об ошибке"
[ $fails -eq 0 ] && echo "Все проверки пройдены" || { echo "НЕ ПРОШЛО: $fails"; exit 1; }

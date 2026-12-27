count = 0

try:
    run()
except* ValueError:
    count += 1

    raise

print(count)

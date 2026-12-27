async def fetch(urls):
    results = []

    async with session() as current:
        async for url in urls:
            results.append(await current.get(url))

        await current.close()

    return results

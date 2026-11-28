/** Пока открывается следующая страница: спокойный каркас вместо пустого экрана. */
export default function Loading() {
  return (
    <main className="mx-auto w-full max-w-[1360px] animate-pulse px-4 pt-10 sm:px-10" aria-busy="true">
      <div className="mb-8 h-10 w-64 rounded-sm bg-sand" />
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {Array.from({ length: 8 }, (_, index) => (
          <div key={index} className="flex flex-col gap-2">
            <div className="aspect-[3/4] rounded-sm bg-sand" />
            <div className="h-4 w-3/4 rounded-sm bg-sand" />
          </div>
        ))}
      </div>
    </main>
  );
}

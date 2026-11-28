import { formatPrice, type Locale } from "@rise/shared";

export function Price({
  price,
  oldPrice,
  locale,
  className = "",
}: {
  price: number;
  oldPrice?: number | null;
  locale: Locale;
  className?: string;
}) {
  if (oldPrice && oldPrice > price) {
    return (
      <span className={className}>
        <span className="font-medium text-brick">{formatPrice(price, locale)}</span>{" "}
        <span className="ml-1.5 text-muted line-through">{formatPrice(oldPrice, locale)}</span>
      </span>
    );
  }
  return <span className={className}>{formatPrice(price, locale)}</span>;
}

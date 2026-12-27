import { useState } from "react";

/**
 * A person's photo, or their initials when there is none or it fails to load.
 * The caller's wrapper sets the size, so the two states take the same space.
 */
export default function PersonPhoto({
  person,
  className,
  initialsClassName,
  onFail,
}) {
  const [failedUrl, setFailedUrl] = useState(null);

  if (person.photo_url && person.photo_url !== failedUrl) {
    return (
      <img
        className={className}
        src={person.photo_url}
        alt={person.name}
        loading="lazy"
        onError={() => {
          setFailedUrl(person.photo_url);
          onFail?.(person.photo_url);
        }}
      />
    );
  }

  const initials = person.name
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  return (
    <span
      className={`person-initials ${initialsClassName}`}
      role="img"
      aria-label={person.name}
    >
      {initials}
    </span>
  );
}

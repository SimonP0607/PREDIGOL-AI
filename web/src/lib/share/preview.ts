/**
 * What a chat draws under a link: a title, a line and a picture (FE-013, UX-632). Whoever draws it asks for the page without a session, so the
 * head carries it for that visitor alone: a reader with a session needs none.
 */
export interface Preview {
  title: string;
  description: string;
  /** The picture's path on PrediGol's own origin, 1200×630. */
  image: string;
}

/** Does this visitor come without a session? */
export function signedOut(cookie: string | null | undefined): boolean {
  return !/predigol_session=/.test(cookie ?? "");
}

const origin = () => String(import.meta.env["VITE_API_BASE_URL"] ?? "").replace(/\/$/, "");
const said = (property: string, content: string) => ({ property, content });

/** A picture of 1200×630 that a chat draws whole. */
function pictureMeta(image: string, alt: string) {
  return [
    said("og:image", `${origin()}${image}`),
    said("og:image:type", /\.jpg$/.test(image) ? "image/jpeg" : "image/png"),
    said("og:image:width", "1200"),
    said("og:image:height", "630"),
    said("og:image:alt", alt),
    { name: "twitter:card", content: "summary_large_image" },
  ];
}

/** The picture of PrediGol, under the link of any page that has none of its own: the public page's (UX-624). */
export const PICTURE = "/share-1/predigol.jpg";
export const anyPage = () =>
  pictureMeta(
    PICTURE,
    "Un estadio de noche y el análisis de un partido en el teléfono: entiende el partido antes de que empiece.",
  );

/** The tags of a preview, for the page at `path`. */
export function previewMeta(path: string, preview: Preview) {
  return [
    said("og:type", "website"),
    said("og:site_name", "PrediGol"),
    said("og:locale", "es_CO"),
    said("og:url", `${origin()}${path}`),
    said("og:title", preview.title),
    said("og:description", preview.description),
    ...pictureMeta(preview.image, `${preview.title}. ${preview.description}`),
  ];
}

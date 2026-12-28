import type { MetadataRoute } from "next";

/** What a phone needs to know to keep Affordly next to its other apps. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/overview",
    name: "Affordly",
    short_name: "Affordly",
    description: "Your money, month by month.",
    start_url: "/overview",
    display: "standalone",
    background_color: "#0a1c12",
    theme_color: "#0a1c12",
    icons: [
      { src: "/icons/192.png", sizes: "192x192", type: "image/png" },
      { src: "/icons/512.png", sizes: "512x512", type: "image/png" },
      { src: "/icons/512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
    shortcuts: [
      { name: "Add a transaction", url: "/overview?add=1" },
      { name: "Can I afford this?", url: "/afford" },
    ],
  };
}

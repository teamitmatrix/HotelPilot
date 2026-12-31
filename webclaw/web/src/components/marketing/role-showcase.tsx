import Image from "next/image";

const roles = [
  {
    title: "Hotel Owners",
    description: "Get a clear overview of business performance and operations.",
    photo: "/marketing/roles/owners.jpg",
    photoAlt: "Luxury hotel lobby representing the property an owner oversees",
    photoWidth: 1600,
    photoHeight: 1067,
    photoPosition: "object-center",
    preview: "/marketing/roles/owners-ui.png",
    previewAlt:
      "HotelPilot analytics cards showing RevPAR, ADR, occupancy, and room revenue",
    previewLabel: "Analytics",
    previewWidth: 1500,
    previewHeight: 660,
    previewSide: "right",
  },
  {
    title: "Hotel Managers",
    description: "Monitor daily activities and coordinate departments.",
    photo: "/marketing/roles/managers.jpg",
    photoAlt: "Hotel managers reviewing daily operations together in a guest room",
    photoWidth: 1600,
    photoHeight: 900,
    photoPosition: "object-[center_30%]",
    preview: "/marketing/roles/managers-ui.png",
    previewAlt: "HotelPilot front desk board used to monitor daily room activity",
    previewLabel: "Operations",
    previewWidth: 1500,
    previewHeight: 415,
    previewSide: "left",
  },
  {
    title: "Front Desk Teams",
    description:
      "Handle reservations, arrivals, departures and guest information.",
    photo: "/marketing/roles/front-desk.jpg",
    photoAlt: "Front desk receptionist assisting a guest at hotel reception",
    photoWidth: 1600,
    photoHeight: 1067,
    photoPosition: "object-center",
    preview: "/marketing/roles/front-desk-ui.png",
    previewAlt: "HotelPilot room board with check-in and room assignment actions",
    previewLabel: "Front desk",
    previewWidth: 880,
    previewHeight: 433,
    previewSide: "right",
  },
  {
    title: "Housekeeping Teams",
    description:
      "Keep track of room status, cleaning assignments and maintenance needs.",
    photo: "/marketing/roles/housekeeping.jpg",
    photoAlt: "Housekeeper preparing a hotel room for the next guest",
    photoWidth: 1600,
    photoHeight: 2400,
    photoPosition: "object-[center_18%]",
    preview: "/marketing/roles/housekeeping-ui.png",
    previewAlt: "HotelPilot housekeeping board showing room status and maintenance",
    previewLabel: "Housekeeping",
    previewWidth: 1510,
    previewHeight: 643,
    previewSide: "left",
  },
] as const;

export function RoleShowcase() {
  return (
    <div className="grid gap-6 md:grid-cols-2">
      {roles.map((role) => (
        <article
          key={role.title}
          className="group flex h-full flex-col overflow-hidden rounded-2xl border border-gold-100 bg-ivory shadow-sm transition duration-300 ease-out hover:-translate-y-1 hover:border-gold-400/70 hover:shadow-lg dark:border-border dark:bg-card motion-reduce:transition-none motion-reduce:hover:translate-y-0"
        >
          <div className="relative aspect-[16/11] overflow-hidden bg-forest-900">
            <Image
              src={role.photo}
              alt={role.photoAlt}
              width={role.photoWidth}
              height={role.photoHeight}
              unoptimized
              className={`h-full w-full object-cover ${role.photoPosition} transition duration-500 ease-out group-hover:scale-[1.04] motion-reduce:transition-none motion-reduce:group-hover:scale-100`}
            />
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-forest-950/55 via-forest-950/10 to-transparent" />
            <figure
              className={`absolute bottom-3 w-[min(62%,16.5rem)] overflow-hidden rounded-xl border border-ivory/30 bg-card shadow-[0_16px_36px_-18px_rgba(22,38,28,0.7)] transition duration-300 ease-out group-hover:-translate-y-1 sm:bottom-4 sm:w-[min(54%,18rem)] motion-reduce:transition-none motion-reduce:group-hover:translate-y-0 ${
                role.previewSide === "left"
                  ? "left-3 sm:left-4"
                  : "right-3 sm:right-4"
              }`}
            >
              <div className="flex items-center gap-1.5 border-b border-forest-900/15 bg-forest-800 px-2.5 py-1.5">
                <span className="size-1.5 rounded-full bg-[#E7C7B8]" aria-hidden="true" />
                <span className="size-1.5 rounded-full bg-[#C9A254]" aria-hidden="true" />
                <span className="size-1.5 rounded-full bg-[#8FA58A]" aria-hidden="true" />
                <figcaption className="ml-1 truncate text-[10px] tracking-wide text-ivory/85">
                  HotelPilot · {role.previewLabel}
                </figcaption>
              </div>
              <Image
                src={role.preview}
                alt={role.previewAlt}
                width={role.previewWidth}
                height={role.previewHeight}
                unoptimized
                className="h-auto w-full bg-ivory"
              />
            </figure>
          </div>
          <div className="flex flex-1 flex-col px-5 py-5 sm:px-6 sm:py-6">
            <h3 className="text-lg font-semibold tracking-tight text-forest-800 dark:text-ivory">
              {role.title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {role.description}
            </p>
          </div>
        </article>
      ))}
    </div>
  );
}

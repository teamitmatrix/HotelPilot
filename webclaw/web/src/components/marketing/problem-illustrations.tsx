import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type IllustrationProps = {
  className?: string;
};

const forest = "#223A2B";
const forestDeep = "#1C3023";
const forestMid = "#506356";
const ivory = "#F3F3EE";
const gold = "#9A7126";
const goldBright = "#C9A254";
const goldSoft = "#E3DCCA";
const muted = "#DADDD7";

function Frame({
  children,
  label,
  className,
}: IllustrationProps & { children: ReactNode; label: string }) {
  return (
    <svg
      viewBox="0 0 640 400"
      role="img"
      aria-label={label}
      className={cn("h-full w-full", className)}
    >
      {children}
    </svg>
  );
}

export function ScatteredOperationsIllustration({ className }: IllustrationProps) {
  return (
    <Frame
      className={className}
      label="A hotel front desk crowded with overlapping logs, keys, and paper notes"
    >
      <rect width="640" height="400" fill={ivory} />
      <rect width="640" height="168" fill={muted} />
      <rect y="168" width="640" height="8" fill={goldSoft} />
      <rect x="36" y="28" width="118" height="92" rx="4" fill={ivory} stroke={forest} strokeWidth="2" />
      <rect x="44" y="36" width="102" height="76" fill="#E6E8E2" />
      <path d="M95 36v76M44 74h102" stroke={forestMid} strokeWidth="1.5" />
      <circle cx="520" cy="58" r="28" fill={goldSoft} />
      <circle cx="520" cy="58" r="18" fill={ivory} />
      <path d="M520 46v14l8 6" stroke={forest} strokeWidth="2.5" strokeLinecap="round" />

      <path d="M0 248c80-18 180-10 260 8 90 20 190 12 380-10v154H0z" fill={goldSoft} />
      <rect x="48" y="214" width="544" height="28" rx="4" fill={forest} />
      <rect x="72" y="242" width="22" height="118" fill={forestDeep} />
      <rect x="546" y="242" width="22" height="118" fill={forestDeep} />

      <g transform="rotate(-14 168 196)">
        <rect x="118" y="168" width="108" height="72" rx="3" fill="#fff" stroke={goldSoft} />
        <path d="M130 186h84M130 200h70M130 214h58" stroke={forestMid} strokeWidth="2" />
      </g>
      <g transform="rotate(9 292 188)">
        <rect x="238" y="158" width="96" height="64" rx="3" fill={goldSoft} />
        <path d="M250 176h72M250 190h54M250 204h40" stroke={gold} strokeWidth="2" />
      </g>
      <g transform="rotate(-6 412 198)">
        <rect x="354" y="164" width="112" height="76" rx="3" fill="#fff" stroke={muted} />
        <rect x="366" y="176" width="28" height="20" rx="2" fill={goldBright} />
        <path d="M402 184h48M366 208h80M366 222h62" stroke={forestMid} strokeWidth="2" />
      </g>
      <g transform="rotate(16 498 210)">
        <rect x="458" y="176" width="78" height="58" rx="3" fill="#fff8e8" stroke={gold} />
        <path d="M470 196h54M470 210h40" stroke={gold} strokeWidth="2" />
      </g>

      <rect x="156" y="248" width="92" height="58" rx="6" fill={forestDeep} />
      <rect x="164" y="256" width="76" height="34" rx="3" fill="#31483a" />
      <circle cx="202" cy="300" r="3" fill={goldBright} />

      <rect x="292" y="252" width="70" height="46" rx="8" fill={forest} />
      <rect x="306" y="240" width="42" height="16" rx="4" fill={forestDeep} />
      <circle cx="327" cy="274" r="10" fill={goldBright} />

      <g>
        <rect x="392" y="246" width="18" height="42" rx="3" fill={gold} />
        <circle cx="401" cy="240" r="9" fill={goldBright} />
        <rect x="418" y="252" width="18" height="38" rx="3" fill={goldBright} />
        <circle cx="427" cy="246" r="9" fill={gold} />
        <rect x="444" y="244" width="18" height="46" rx="3" fill={forest} />
        <circle cx="453" cy="238" r="9" fill={forestMid} />
      </g>

      <rect x="86" y="268" width="52" height="70" rx="4" fill="#fff" stroke={forest} strokeWidth="1.5" />
      <path d="M96 286h32M96 300h24M96 314h28" stroke={forestMid} strokeWidth="2" />
      <rect x="512" y="262" width="64" height="80" rx="6" fill={ivory} stroke={gold} strokeWidth="2" />
      <circle cx="544" cy="292" r="12" fill={goldSoft} />
      <path d="M528 322h32" stroke={gold} strokeWidth="2" />
    </Frame>
  );
}

export function LimitedVisibilityIllustration({ className }: IllustrationProps) {
  return (
    <Frame
      className={className}
      label="A hotel occupancy board half obscured, with incomplete performance figures"
    >
      <rect width="640" height="400" fill={ivory} />
      <rect width="640" height="400" fill="url(#lv-wash)" />
      <defs>
        <linearGradient id="lv-wash" x1="0" x2="1" y1="0" y2="1">
          <stop offset="0" stopColor={muted} />
          <stop offset="1" stopColor={ivory} />
        </linearGradient>
        <linearGradient id="lv-fog" x1="0" x2="1">
          <stop offset="0" stopColor={ivory} stopOpacity="0" />
          <stop offset="0.45" stopColor={ivory} stopOpacity="0.55" />
          <stop offset="1" stopColor={ivory} stopOpacity="0.96" />
        </linearGradient>
      </defs>

      <rect x="48" y="40" width="360" height="250" rx="10" fill={forestDeep} />
      <rect x="62" y="54" width="332" height="28" rx="4" fill={forest} />
      <text x="76" y="73" fill={goldBright} fontSize="13" fontFamily="ui-sans-serif, system-ui">
        Occupancy board
      </text>

      {[
        { x: 74, y: 98, fill: goldBright, label: "101" },
        { x: 148, y: 98, fill: goldSoft, label: "102" },
        { x: 222, y: 98, fill: "#31483a", label: "103" },
        { x: 296, y: 98, fill: goldBright, label: "104" },
        { x: 74, y: 168, fill: goldSoft, label: "201" },
        { x: 148, y: 168, fill: "#31483a", label: "202" },
        { x: 222, y: 168, fill: goldBright, label: "203" },
        { x: 296, y: 168, fill: goldSoft, label: "204" },
        { x: 74, y: 238, fill: "#31483a", label: "301" },
        { x: 148, y: 238, fill: goldBright, label: "302" },
        { x: 222, y: 238, fill: goldSoft, label: "303" },
        { x: 296, y: 238, fill: "#31483a", label: "304" },
      ].map((room) => (
        <g key={room.label}>
          <rect x={room.x} y={room.y} width="62" height="52" rx="5" fill={room.fill} />
          <text
            x={room.x + 10}
            y={room.y + 22}
            fill={room.fill === goldBright || room.fill === goldSoft ? forest : ivory}
            fontSize="12"
            fontFamily="ui-sans-serif, system-ui"
          >
            {room.label}
          </text>
        </g>
      ))}

      <rect x="230" y="40" width="178" height="250" fill="url(#lv-fog)" />
      <rect x="392" y="40" width="16" height="250" fill={ivory} opacity="0.7" />

      <rect x="430" y="56" width="162" height="248" rx="10" fill="#fff" stroke={goldSoft} />
      <text x="448" y="84" fill={forest} fontSize="13" fontFamily="ui-sans-serif, system-ui">
        Today
      </text>
      <text x="448" y="108" fill={forestMid} fontSize="11" fontFamily="ui-sans-serif, system-ui">
        Occupancy
      </text>
      <rect x="448" y="118" width="126" height="8" rx="4" fill={muted} />
      <rect x="448" y="118" width="54" height="8" rx="4" fill={goldBright} />
      <text x="448" y="150" fill={forestMid} fontSize="11" fontFamily="ui-sans-serif, system-ui">
        Revenue
      </text>
      <rect x="448" y="160" width="126" height="8" rx="4" fill={muted} />
      <rect x="448" y="160" width="22" height="8" rx="4" fill={gold} opacity="0.45" />
      <text x="448" y="192" fill={forestMid} fontSize="11" fontFamily="ui-sans-serif, system-ui">
        ADR / RevPAR
      </text>
      <text x="448" y="220" fill={forest} fontSize="22" fontFamily="ui-sans-serif, system-ui">
        —
      </text>
      <rect x="448" y="240" width="86" height="12" rx="3" fill={goldSoft} />
      <rect x="448" y="266" width="110" height="8" rx="3" fill={muted} />

      <rect x="48" y="312" width="544" height="56" rx="8" fill="#fff" stroke={goldSoft} />
      <rect x="68" y="328" width="72" height="24" rx="4" fill={goldSoft} />
      <rect x="152" y="328" width="72" height="24" rx="4" fill={muted} />
      <rect x="236" y="328" width="72" height="24" rx="4" fill={goldSoft} opacity="0.55" />
      <rect x="320" y="328" width="72" height="24" rx="4" fill={muted} opacity="0.45" />
      <rect x="404" y="328" width="72" height="24" rx="4" fill={muted} opacity="0.25" />
      <rect x="488" y="328" width="84" height="24" rx="4" fill={muted} opacity="0.12" />
    </Frame>
  );
}

export function DisconnectedTeamsIllustration({ className }: IllustrationProps) {
  return (
    <Frame
      className={className}
      label="Front desk, housekeeping, and management working in separate hotel areas"
    >
      <rect width="640" height="400" fill={ivory} />
      <rect width="640" height="56" fill={forestDeep} />
      <text x="28" y="34" fill={ivory} fontSize="14" fontFamily="ui-sans-serif, system-ui">
        Hotel operations
      </text>
      <rect x="196" y="56" width="18" height="344" fill={muted} />
      <rect x="426" y="56" width="18" height="344" fill={muted} />

      <rect x="18" y="78" width="168" height="292" rx="8" fill="#fff" />
      <rect x="18" y="78" width="168" height="36" fill={forest} />
      <text x="32" y="101" fill={ivory} fontSize="13" fontFamily="ui-sans-serif, system-ui">
        Front desk
      </text>
      <rect x="40" y="136" width="124" height="72" rx="6" fill={goldSoft} />
      <rect x="52" y="148" width="100" height="10" rx="2" fill={gold} opacity="0.45" />
      <rect x="52" y="166" width="72" height="8" rx="2" fill={forestMid} opacity="0.35" />
      <rect x="40" y="224" width="56" height="78" rx="4" fill={ivory} stroke={gold} />
      <path d="M50 244h36M50 258h28M50 272h32" stroke={gold} strokeWidth="2" />
      <rect x="108" y="232" width="56" height="70" rx="4" fill={forest} />
      <rect x="116" y="242" width="40" height="28" rx="3" fill="#31483a" />
      <circle cx="136" cy="286" r="4" fill={goldBright} />
      <rect x="40" y="318" width="124" height="28" rx="4" fill={goldSoft} />
      <circle cx="56" cy="332" r="6" fill={goldBright} />
      <text x="68" y="336" fill={forestMid} fontSize="11" fontFamily="ui-sans-serif, system-ui">
        Guest waiting
      </text>

      <rect x="224" y="78" width="192" height="292" rx="8" fill="#fff" />
      <rect x="224" y="78" width="192" height="36" fill={forest} />
      <text x="238" y="101" fill={ivory} fontSize="13" fontFamily="ui-sans-serif, system-ui">
        Housekeeping
      </text>
      <rect x="248" y="138" width="70" height="48" rx="4" fill={goldSoft} />
      <rect x="328" y="138" width="70" height="48" rx="4" fill="#f4d7d2" />
      <text x="258" y="166" fill={forest} fontSize="11" fontFamily="ui-sans-serif, system-ui">
        Clean
      </text>
      <text x="338" y="166" fill="#8a3b32" fontSize="11" fontFamily="ui-sans-serif, system-ui">
        Dirty
      </text>
      <rect x="268" y="214" width="96" height="54" rx="6" fill={forest} />
      <rect x="278" y="196" width="76" height="22" rx="4" fill={forestDeep} />
      <circle cx="286" cy="276" r="10" fill={gold} />
      <circle cx="346" cy="276" r="10" fill={gold} />
      <rect x="248" y="304" width="144" height="42" rx="5" fill={goldSoft} />
      <text x="260" y="322" fill={forest} fontSize="11" fontFamily="ui-sans-serif, system-ui">
        103 · Vacant Dirty
      </text>
      <text x="260" y="338" fill={forestMid} fontSize="10" fontFamily="ui-sans-serif, system-ui">
        Cleaning pending
      </text>

      <rect x="454" y="78" width="168" height="292" rx="8" fill="#fff" />
      <rect x="454" y="78" width="168" height="36" fill={forest} />
      <text x="468" y="101" fill={ivory} fontSize="13" fontFamily="ui-sans-serif, system-ui">
        Management
      </text>
      <rect x="476" y="136" width="124" height="78" rx="6" fill={forestDeep} />
      <rect x="488" y="150" width="18" height="40" fill={goldBright} />
      <rect x="514" y="164" width="18" height="26" fill={goldSoft} />
      <rect x="540" y="156" width="18" height="34" fill={gold} />
      <rect x="566" y="172" width="18" height="18" fill={muted} />
      <rect x="476" y="232" width="124" height="86" rx="5" fill={ivory} stroke={muted} />
      <path d="M490 252h96M490 268h74M490 284h86M490 300h60" stroke={forestMid} strokeWidth="2" />
      <rect x="476" y="332" width="124" height="22" rx="4" fill={goldSoft} />

      <path d="M196 188h18" stroke={gold} strokeWidth="2" strokeDasharray="3 5" />
      <path d="M426 188h18" stroke={gold} strokeWidth="2" strokeDasharray="3 5" />
      <circle cx="205" cy="188" r="5" fill={ivory} stroke={gold} />
      <circle cx="435" cy="188" r="5" fill={ivory} stroke={gold} />
    </Frame>
  );
}

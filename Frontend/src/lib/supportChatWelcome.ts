/** Time-based greeting + question-type hints for the assistant (widget + full page). */

function timeGreeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

export function assistantWelcomeMarkdown(opts: { compact: boolean }): string {
  const t = timeGreeting();
  const head = `${t}! I'm here to help with **buses**, **travel timing / weather**, and **support** questions.`;

  const kinds = opts.compact
    ? [
        "**Routes & times** — e.g. *Dhaka to Jessore tomorrow* or *Faridpur to Madhukhali on 2026-04-15*.",
        "**Weather / when to go** — e.g. *Is evening travel OK if it might rain?*",
        "**Trip problems** — delays, seats, payment; I pick up signals for staff queues.",
        "**Greetings** — *Hi*, *thanks*, or *what can you do?* get a quick tailored reply.",
      ]
    : [
        "**Routes & times** — name origin, destination, and day (ISO `YYYY-MM-DD` or say *tomorrow*).",
        "**Weather / timing** — ask about monsoon, heat, or the best window to leave.",
        "**Support** — describe what went wrong; sign in here to link a ticket ID or **file a ticket** after we draft one.",
        "**Small talk** — *hello*, *thank you*, *bye*, or *what can you help with?* — I answer those directly without running the heavy ticket classifier.",
        "On any page, use the **Help** button for this same assistant in a compact window.",
      ];

  const bullets = kinds.map((line) => `- ${line}`).join("\n");
  return `${head}\n\n**Try asking about:**\n\n${bullets}`;
}

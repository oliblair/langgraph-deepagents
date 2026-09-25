import { Suspense } from "react";

import { Studio } from "@/components/Studio";

export default function Page() {
  return (
    <Suspense>
      <Studio />
    </Suspense>
  );
}

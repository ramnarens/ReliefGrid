import { describe, expect, it } from "vitest";
import { API_BASE } from "@/lib/api";

describe("ReliefGrid frontend config", () => {
  it("uses localhost:8000 as default API_BASE", () => {
    expect(API_BASE).toBe("http://localhost:8000");
  });
});

import { describe, expect, it } from "vitest";
import { cartTotal, formatMoney, isValidEmail } from "./utils";

describe("utils", () => {
  it("calcula o total do carrinho", () => {
    expect(cartTotal({ 1: "32.90", 2: "45.00" }, { 1: 2, 2: 1 })).toBeCloseTo(110.8);
  });

  it("ignora produto sem preço", () => {
    expect(cartTotal({}, { 99: 3 })).toBe(0);
  });

  it("formata em reais", () => {
    expect(formatMoney("110.80").replace(/\s/g, " ")).toBe("R$ 110,80");
  });

  it("valida e-mail", () => {
    expect(isValidEmail("diego@example.com")).toBe(true);
    expect(isValidEmail("diego@")).toBe(false);
  });
});

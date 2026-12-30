import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

vi.stubGlobal("fetch", vi.fn());
beforeEach(() => { vi.mocked(globalThis.fetch).mockReset(); });
afterEach(cleanup);

HTMLDialogElement.prototype.showModal = function () { this.setAttribute("open", ""); };
HTMLDialogElement.prototype.close = function () { this.removeAttribute("open"); };

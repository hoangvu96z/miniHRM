import { ApiError, http } from "./http"

describe("http", () => {
  afterEach(() => vi.restoreAllMocks())

  it("sends the CSRF header and JSON body", async () => {
    const spy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }))
    await http.post("/api/jobs", { title: "x" })
    const init = spy.mock.calls[0][1]!
    expect((init.headers as Record<string, string>)["X-Requested-With"]).toBe("minihrm")
    expect(init.body).toBe('{"title":"x"}')
  })

  it("turns API errors into ApiError with the Vietnamese message", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: { code: "insufficient_credits", message: "Không đủ credit." } }), {
        status: 402,
      }),
    )
    await expect(http.get("/api/me")).rejects.toMatchObject({ status: 402, code: "insufficient_credits" })
    await expect(http.get("/api/me")).rejects.toBeInstanceOf(ApiError)
  })
})

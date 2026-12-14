(() => {
    async function request(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });

    const contentType = response.headers.get("content-type") || "";
    let data;
    if (contentType.includes("application/json")) {
      data = await response.json();
    } else {
      // Server returned HTML (usually a 500 traceback page in debug mode)
      const text = await response.text();
      throw new Error(
        response.ok
          ? "Unexpected non-JSON response"
          : `Server error (${response.status}) — check the Flask terminal`
      );
    }

    if (!response.ok) {
      throw new Error(data.error || `Request failed: ${response.status}`);
    }

    return data;
  }
  
  window.REMSApi = {
    get: (url) => request(url),

    post: (url, body) =>
      request(url, {
        method: "POST",
        body: JSON.stringify(body),
      }),

    patch: (url, body) =>
      request(url, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),

    put: (url, body) =>
      request(url, {
        method: "PUT",
        body: JSON.stringify(body),
      }),

    delete: (url) =>
      request(url, {
        method: "DELETE",
      }),
  };
})();

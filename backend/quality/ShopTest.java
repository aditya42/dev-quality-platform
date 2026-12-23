import java.net.URI;
import java.net.http.*;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class ShopTest {
    private HttpResponse<String> get(String path) throws Exception {
        URI url = URI.create(System.getenv("QA_FIXTURE") + path);
        return HttpClient.newHttpClient().send(HttpRequest.newBuilder(url).GET().build(),
            HttpResponse.BodyHandlers.ofString());
    }

    @Test void requiresLogin() throws Exception {
        assertEquals(401, get("/orders").statusCode());
    }

    @Test void catalog() throws Exception {
        var result = get("/catalog");
        assertEquals(200, result.statusCode());
        assertTrue(result.body().contains("Notebook"));
        assertTrue(result.body().contains("\"price\":125"));
    }
}

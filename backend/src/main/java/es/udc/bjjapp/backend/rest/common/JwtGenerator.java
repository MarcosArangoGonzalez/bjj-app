package es.udc.bjj_app.backend.rest.common;

public interface JwtGenerator {

	String generate(JwtInfo info);

	JwtInfo getInfo(String token);

}
